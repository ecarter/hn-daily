#!/usr/bin/env bash
# Deploy site/ to a direct-upload Cloudflare Pages project. The project name (`pages_project`) and the file
# that sets CLOUDFLARE_API_TOKEN (`pages_token_file`) come from config.toml / config.local.toml.
#
# The project is direct-upload, not git-connected. `wrangler pages deploy` uploads a directory exactly as it sits
# on disk (it ignores .gitignore and .assetsignore), so the upload is staged here with rsync, and the staged tree
# is checked before anything is sent: no bookkeeping (_state/), only the file types the pages use.
set -euo pipefail
cd "$(dirname "$0")/.."

# Timestamped phase markers, so a hang in an unattended run shows where it stopped (output goes to deploy.log).
phase() { echo "[$(date +%H:%M:%S)] $*"; }

[ -d site ] || { echo "no site/ to deploy" >&2; exit 1; }

# Settings, read with the Python that runs the build (or the project venv when run by hand).
py="${HN_DAILY_PYTHON:-}"
[ -n "$py" ] || { [ -x .venv/bin/python ] && py=.venv/bin/python || py=python3; }
setting() { "$py" -m hn_daily.config "$1"; }
project="$(setting pages_project)"
token_file="$(setting pages_token_file)"
token_file="${token_file/#\~/$HOME}"
[ -n "$project" ] || { echo "pages_project is not set in config.toml or config.local.toml" >&2; exit 1; }
[ -n "$token_file" ] || { echo "pages_token_file is not set in config.toml or config.local.toml" >&2; exit 1; }

phase staging
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
rsync -a --exclude '_state/' --exclude '*.bmp' --exclude '.DS_Store' site/ "$stage/"

# Refuse to deploy if anything unexpected survived staging.
bad="$(cd "$stage" && find . -type f ! -name '*.html' ! -name '*.jpg' ! -name '*.json' | head -5)"
leak="$(cd "$stage" && find . -path '*_state*' | head -3)"
if [ -n "$bad" ] || [ -n "$leak" ]; then
  echo "refusing to deploy, unexpected files in the staged tree:" >&2
  printf '%s\n' $bad $leak >&2
  exit 1
fi
echo "staged $(find "$stage" -type f | wc -l | tr -d ' ') files for Pages project $project"
[ "${DRY_RUN:-}" = 1 ] && { echo "dry run, nothing uploaded"; exit 0; }

phase loading node
export NVM_DIR="$HOME/.nvm"
# shellcheck disable=SC1091
[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"
nvm use 24 >/dev/null 2>&1 || true

# Keep the token file outside iCloud Drive: with "Optimize Mac Storage" files there can be cloud-only placeholders,
# and a launchd job reading one either hangs or fails with "Resource deadlock avoided".
set -a
. "$token_file" || { echo "could not read $token_file" >&2; exit 1; }
set +a
[ -n "${CLOUDFLARE_API_TOKEN:-}" ] || { echo "CLOUDFLARE_API_TOKEN missing after reading $token_file" >&2; exit 1; }

phase "running wrangler (node $(node --version 2>/dev/null || echo missing))"
# Pinned so an unattended 05:00 run never picks up a new major version on its own.
npx --yes wrangler@4.159.0 pages deploy "$stage" --project-name "$project" --branch main --commit-dirty=true
