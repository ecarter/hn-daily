"""The digest page in three layouts, and the archive index.

Neutral graphite page; every card takes its accent from its own image (`media.probe`), so the colour
of a day comes from that day's stories. All text from the web or the model is escaped.
"""

from __future__ import annotations

import datetime as dt
import re
from html import escape

VARIANTS = {"bento": "index.html", "masonry": "masonry.html", "scan": "scan.html"}
NEUTRAL = "#8b8f97"
# Preview images from these are mostly text (repo cards, abstract pages); never blow them up into a feature.
TEXTY = {"github.com", "arxiv.org", "twitter.com", "x.com", "news.ycombinator.com", "gist.github.com"}


def _photogenic(s: dict) -> bool:
    return s.get("image_source") == "preview" and s["domain"] not in TEXTY

CSS = """
@property --a{syntax:'<color>';inherits:true;initial-value:#8b8f97}
:root{--bg:#0a0a0b;--panel:#121214;--panel2:#17171a;--line:#222226;--ink:#ecebe8;--soft:#a3a29e;--faint:#68676a;
--serif:ui-serif,"New York","Iowan Old Style",Georgia,serif;--a:#8b8f97}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;overflow-x:clip;background:var(--bg);color:var(--ink);font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:inherit;text-decoration:none}
button{font:inherit;color:inherit}
.wrap{padding:1.5rem 2.5rem 4rem}

/* header */
header.top{display:flex;flex-wrap:wrap;align-items:center;gap:6px 18px}
header.top h1{margin:0;font:600 22px/1.1 var(--serif);letter-spacing:-.01em}
header.top h1 .home{color:inherit;text-decoration:none}
header.top h1 .home:hover{color:#fff}
header.top h1 .home:hover small{color:var(--soft)}
header.top h1 small{font:500 11px system-ui;letter-spacing:.16em;text-transform:uppercase;color:var(--faint);
margin-right:10px;vertical-align:3px}
header.top .stats{color:var(--faint);font-size:12.5px}
header.top .right{margin-left:auto;display:flex;align-items:center;gap:16px;font-size:12.5px;color:var(--soft)}
header.top .right a:hover{color:var(--ink)}
.seg{display:flex;background:var(--panel);border:1px solid var(--line);padding:2px}
.seg a{padding:4px 11px;color:var(--faint)}
.seg a.on{background:#26262a;color:var(--ink)}
.seg a:hover{color:var(--ink)}

/* hero */
.hero{position:relative;height:clamp(360px,58vh,600px);overflow:hidden;margin:1.5rem 0 0;
background:#000;isolation:isolate;transition:--a 1.2s ease;box-shadow:0 30px 80px -40px var(--a)}
.slide{position:absolute;inset:0;opacity:0;transition:opacity 1.1s ease;pointer-events:none;cursor:pointer}
.slide.on{opacity:1;pointer-events:auto}
.slide .bg{position:absolute;inset:-60px;width:calc(100% + 120px);height:calc(100% + 120px);object-fit:cover;
filter:blur(50px) saturate(1.3) brightness(.55)}
.slide .fg{position:absolute;right:0;top:0;height:100%;width:66%;object-fit:cover;object-position:top center;
-webkit-mask-image:linear-gradient(90deg,transparent,#000 38%);mask-image:linear-gradient(90deg,transparent,#000 38%)}
.slide.on .fg{animation:kb 10s ease-out both}
@keyframes kb{from{transform:scale(1.07)}to{transform:scale(1)}}
.slide .none-bg{position:absolute;inset:0;background:radial-gradient(700px 400px at 75% 40%,
color-mix(in oklab,var(--a) 35%,transparent),transparent 70%),#0d0d0f}
.slide .txt{position:absolute;inset:0 auto 0 0;width:min(600px,56%);padding:56px 44px 40px;display:flex;
flex-direction:column;justify-content:flex-end;gap:12px;
background:linear-gradient(90deg,rgba(7,7,8,.9) 30%,rgba(7,7,8,.55) 75%,transparent)}
.slide .why{align-self:flex-start;font-size:12px;font-weight:600;color:var(--a);padding:4px 11px;
border:1px solid color-mix(in oklab,var(--a) 55%,transparent);background:rgba(0,0,0,.35);backdrop-filter:blur(8px)}
.slide h2{margin:0;font:600 clamp(26px,3.1vw,46px)/1.04 var(--serif);letter-spacing:-.015em;text-wrap:balance}
.slide p{margin:0;color:#d6d4cf;font-size:15px;line-height:1.5;display:-webkit-box;-webkit-line-clamp:3;
-webkit-box-orient:vertical;overflow:hidden;max-width:52ch}
.slide .meta{font-size:12.5px;color:var(--soft)}
.slide .more{font-size:12.5px;color:var(--a)}
.bars{position:absolute;z-index:3;top:18px;left:44px;right:44px;display:flex;gap:6px}
.bar{flex:1;height:3px;padding:8px 0;margin:-8px 0;background:none;border:0;cursor:pointer;position:relative;box-sizing:content-box}
.bar::before{content:"";position:absolute;left:0;right:0;top:8px;height:3px;background:rgba(255,255,255,.2);}
.bar i{position:absolute;left:0;top:8px;height:3px;width:0;background:#fff;}
.bar.done i{width:100%}
.bar.on i{animation:fill 7s linear forwards}
.hero.paused .bar.on i{animation-play-state:paused}
@keyframes fill{to{width:100%}}
.hero .nav{position:absolute;z-index:3;top:50%;translate:0 -50%;width:42px;height:42px;
border:1px solid rgba(255,255,255,.18);background:rgba(10,10,12,.5);backdrop-filter:blur(8px);cursor:pointer;
opacity:0;transition:opacity .2s;font-size:18px}
.hero:hover .nav{opacity:1}
.hero .prev{left:14px}.hero .next{right:14px}

/* sections */
h3.sec{font:500 11px system-ui;text-transform:uppercase;letter-spacing:.16em;color:var(--soft);margin:3rem 0 .9rem;
display:flex;align-items:center;gap:10px}
h3.sec::after{content:"";flex:1;height:1px;background:linear-gradient(90deg,var(--line),transparent)}
h3.sec .n{color:var(--faint);letter-spacing:0}

/* tiles, shared */
.tile{position:relative;container-type:inline-size;overflow:hidden;background:var(--panel);cursor:pointer;outline:none;
border:1px solid var(--line);transition:border-color .25s,box-shadow .25s,transform .25s}
.tile:hover,.tile:focus-visible{border-color:color-mix(in oklab,var(--a) 60%,transparent);
box-shadow:0 0 0 1px color-mix(in oklab,var(--a) 25%,transparent),0 14px 40px -14px color-mix(in oklab,var(--a) 55%,transparent);
transform:translateY(-2px)}
.ph{position:relative;overflow:hidden;background:#0e0e10}
.ph img{width:100%;height:100%;object-fit:cover;object-position:top center;display:block;transition:transform .6s ease}
.tile:hover .ph img{transform:scale(1.04)}
.ph.none{display:flex;align-items:flex-start;padding:calc(8px + 1.5cqi);background:radial-gradient(90cqi 55cqi at 30% 10%,
color-mix(in oklab,var(--a) 22%,transparent),transparent 70%),#111114}
.ph.none .d{position:relative;font:500 clamp(10px,7px + 1cqi,13px) system-ui;letter-spacing:.14em;text-transform:uppercase;color:var(--faint)}
.ph.none .g{position:absolute;right:4cqi;top:-2cqi;font:700 40cqi/1 var(--serif);color:rgba(255,255,255,.06)}

/* bento: each theme is a section, a full-width header (title left, story count right) over its own grid */
.group{margin-bottom:3rem}
.ghead{display:flex;align-items:baseline;justify-content:space-between;gap:1rem;padding:0 2px 12px;margin-bottom:10px;
position:relative}
.ghead::after{content:"";position:absolute;left:0;right:0;bottom:0;height:1px;
background:linear-gradient(90deg,var(--a),color-mix(in oklab,var(--a) 30%,var(--line)) 35%,var(--line))}
.ghead .gt{margin:0;font:500 clamp(26px,2.3vw,38px)/1.05 var(--serif);letter-spacing:-.015em;text-wrap:balance}
.ghead .gc{flex:none;font:500 11px system-ui;letter-spacing:.16em;text-transform:uppercase;color:var(--faint)}
/* type inside a tile scales with the tile's own width (cqi), so widened tiles grow their text too */
.tile h4{margin:0;font-weight:600;font-size:clamp(13px,8px + 2.7cqi,30px);letter-spacing:-.005em;line-height:1.22;
display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;text-wrap:pretty}
.tile .meta{font-size:clamp(10.5px,7.5px + 1.2cqi,14px);color:var(--faint);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tile .meta b{font-weight:500;color:var(--soft)}
.tile .sum{margin:0;color:#c9c7c2;font-size:clamp(12px,8.5px + 1.4cqi,16px);display:-webkit-box;-webkit-line-clamp:2;
-webkit-box-orient:vertical;overflow:hidden;max-width:70ch}
.out{position:absolute;z-index:2;top:8px;right:8px;width:28px;height:28px;display:grid;
place-items:center;background:rgba(10,10,12,.6);backdrop-filter:blur(6px);border:1px solid rgba(255,255,255,.12);
font-size:13px;opacity:0;transition:opacity .2s}
.tile:hover .out,.tile:focus-visible .out{opacity:1}
.cap{display:flex;flex-direction:column;gap:4px}
.overlay .cap{position:absolute;inset:auto 0 0 0;padding:calc(22px + 5cqi) calc(8px + 1.6cqi) calc(7px + 1.4cqi);
background:linear-gradient(transparent,rgba(6,6,7,.78) 40%,rgba(6,6,7,.94))}
.overlay .meta{color:#9d9b97}

/* strip of stories missed overnight */
/* strip of stories missed overnight: packed into balanced full-width rows (see pack() in the script) */
.strip{display:grid;gap:6px;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));grid-auto-rows:220px}
.strip .ph{position:absolute;inset:0}

/* packed grids (bento, scan): JS sets the column count, row height and each tile's area so every row
   fills the full width; the rules here are only the pre-script fallback */
.packed{display:grid;gap:6px;grid-template-columns:repeat(auto-fit,minmax(460px,1fr));grid-auto-rows:310px}
.packed .ph{position:absolute;inset:0}
.v-bento .grid .tile.lead,.v-bento .grid .tile.wide{grid-column:span 2}
.v-bento .grid .tile.lead{grid-row:span 2}
.v-bento .grid .lead h4{font-family:var(--serif);font-size:clamp(18px,8px + 3.3cqi,40px);line-height:1.1}
/* summary on hover: the image dims and the description slides up under the headline */
.overlay .ph::after{content:"";position:absolute;inset:0;background:rgba(6,6,7,0);transition:background .3s ease}
.overlay:hover .ph::after,.overlay:focus-visible .ph::after{background:rgba(6,6,7,.6)}
.overlay .sum{max-height:0;opacity:0;margin-top:-4px;-webkit-line-clamp:5;
transition:max-height .4s ease,opacity .3s ease,margin-top .4s ease}
.overlay:hover .sum,.overlay:focus-visible .sum{max-height:9em;opacity:1;margin-top:2px}
.v-scan .overlay .sum{-webkit-line-clamp:3}
.v-bento .grid .lead .sum{max-height:3em;opacity:1;margin-top:0;-webkit-line-clamp:2}
.v-bento .grid .lead:hover .sum,.v-bento .grid .lead:focus-visible .sum{max-height:12em;-webkit-line-clamp:7}

/* layout: masonry (JS deals tiles into the shortest column, then stretches images so columns end flush) */
.mason{columns:auto 460px;column-gap:8px}
.mason>*{break-inside:avoid;margin-bottom:8px}
.mason.ready{columns:auto;display:flex;gap:8px;align-items:flex-start}
.mason.flush{align-items:stretch}
.mason .col{flex:1;min-width:0;display:flex;flex-direction:column;gap:8px}
.mason .col>*{margin:0;flex:1 0 auto}
.mason .col>.tile.text{flex-grow:0}
.v-masonry .grid .tile{display:flex;flex-direction:column}
.v-masonry .grid .ph{aspect-ratio:var(--ar);flex:1 0 auto}
.v-masonry .grid .ph img{position:absolute;inset:0}
.v-masonry .grid .ph.none{display:none}
.v-masonry .grid .tile.text{border-top:2px solid color-mix(in oklab,var(--a) 70%,transparent)}
.v-masonry .grid .tile.text h4{font-family:var(--serif);font-size:clamp(17px,9px + 3.4cqi,30px);line-height:1.16;-webkit-line-clamp:4}
.v-masonry .grid .tile.text .cap{padding-top:14px}
.tag{font:600 10px system-ui;letter-spacing:.13em;text-transform:uppercase;color:color-mix(in oklab,var(--t) 85%,#fff);
display:flex;align-items:center;gap:6px}
.tag::before{content:"";width:6px;height:6px;background:var(--t);box-shadow:0 0 8px var(--t)}
.v-masonry .grid .cap{padding:calc(7px + 1.4cqi) calc(8px + 1.6cqi) calc(9px + 1.4cqi)}
.v-masonry .grid .sum{-webkit-line-clamp:3}

/* layout: scan (dense: one grid, headline only, the theme tag marks where each group begins) */
.v-scan .packed{gap:3px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));grid-auto-rows:150px}
.v-scan .grid h4{-webkit-line-clamp:2;font-size:clamp(12px,7px + 2.4cqi,17px)}
.v-scan .grid .meta{display:none}
.v-scan .grid .overlay:hover .meta,.v-scan .grid .overlay:focus-visible .meta{display:block}
.v-scan .overlay .cap{padding:calc(16px + 4cqi) calc(7px + 1.4cqi) calc(6px + 1.2cqi)}
.v-scan .tag{font-size:9.5px;margin-bottom:1px}

/* earlier + archive */
.earlier{columns:3 300px;column-gap:24px;font-size:13px;color:var(--soft);padding:0;margin:0;list-style:none}
.earlier li{break-inside:avoid;padding:4px 0;border-bottom:1px solid #19191c}
.earlier a:hover{color:var(--ink)}
.earlier .m{color:var(--faint);font-size:11.5px;margin-left:6px}
/* archive: one row per day */
.days{margin-top:1.5rem}
.day{display:grid;grid-template-columns:minmax(220px,300px) 1fr;gap:2rem;padding:2rem 0;border-top:1px solid var(--line)}
.when{display:flex;flex-direction:column;gap:6px;align-self:start}
.when .wd{font:500 clamp(30px,3vw,46px)/1 var(--serif);letter-spacing:-.02em}
.when:hover .wd{color:#fff}
.when .dm{font:500 12px system-ui;letter-spacing:.16em;text-transform:uppercase;color:var(--soft)}
.when .st{margin-top:10px;color:var(--faint);font-size:13px;display:flex;gap:10px;align-items:center}
.unread{font:600 10.5px system-ui;letter-spacing:.12em;text-transform:uppercase;color:#0b0b0c;background:#d9d6cf;padding:3px 8px}
.unread.none{background:transparent;color:var(--faint);border:1px solid var(--line)}
.when .tl{margin-top:6px;color:var(--faint);font-size:12.5px;line-height:1.6}
.thumbs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px}
.th{position:relative;aspect-ratio:16/10;overflow:hidden;background:var(--panel);container-type:inline-size}
.th img{width:100%;height:100%;object-fit:cover;object-position:top center;display:block;transition:transform .5s ease,filter .3s ease}
.th span{position:absolute;inset:auto 0 0 0;padding:calc(18px + 6cqi) calc(8px + 2cqi) calc(7px + 1.5cqi);font-weight:600;
font-size:clamp(11px,6px + 2.6cqi,16px);line-height:1.25;background:linear-gradient(transparent,rgba(6,6,7,.9) 45%);
display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.th:hover img{transform:scale(1.04)}
.th:hover{outline:2px solid var(--a);outline-offset:-2px}
.th.seen img{filter:grayscale(.85) brightness(.5)}
.th.seen span{color:#9e9c97}

/* story panel: a full-screen dialog; the left side is a live overlay on the page, the panel sits on the right */
dialog#drawer{position:fixed;inset:0;margin:0;width:100vw;height:100dvh;max-width:none;max-height:none;border:0;
padding:0;background:transparent;color:var(--ink);overflow:hidden;transition:--a .6s ease}
dialog#drawer::backdrop{background:transparent}
.d-aura{position:absolute;inset:0;cursor:zoom-out;animation:fade .3s ease;
background:radial-gradient(70vw 110vh at 100% 50%,color-mix(in oklab,var(--a) 26%,transparent),transparent 65%),
linear-gradient(0deg,rgba(6,6,7,.97),rgba(6,6,7,.9) 26%,transparent 52%),
linear-gradient(90deg,rgba(6,6,7,.3),rgba(6,6,7,.82) 62%)}
@keyframes fade{from{opacity:0}}
.d-where{position:absolute;left:2.5rem;bottom:4.6rem;right:calc(clamp(560px,46vw,820px) + 3rem);display:flex;
flex-direction:column;gap:10px;pointer-events:none}
.d-theme{font:500 clamp(34px,4vw,64px)/1 var(--serif);letter-spacing:-.02em;text-wrap:balance;
text-shadow:0 2px 30px rgba(0,0,0,.6)}
.d-count{font:600 11px system-ui;letter-spacing:.2em;text-transform:uppercase;color:var(--a)}
.d-keys{position:absolute;left:2.5rem;bottom:1.8rem;font-size:12px;color:var(--soft);pointer-events:none;
display:flex;flex-wrap:wrap;gap:6px 16px}
.d-panel{position:absolute;top:0;right:0;bottom:0;width:clamp(560px,46vw,820px);max-width:100vw;background:#101012;
border-left:1px solid color-mix(in oklab,var(--a) 35%,var(--line));box-shadow:-50px 0 120px rgba(0,0,0,.65);
animation:slidein .3s cubic-bezier(.2,.8,.2,1)}
@keyframes slidein{from{transform:translateX(60px);opacity:0}}
.d-prog{position:absolute;z-index:3;top:0;left:0;right:0;height:3px;background:rgba(255,255,255,.06)}
.d-prog i{display:block;height:100%;width:0;background:var(--a);box-shadow:0 0 12px var(--a);transition:width .35s ease}
.d-inner{height:100%;overflow-y:auto;overscroll-behavior:contain;outline:none}
.d-inner.flip>*{animation:flip .34s cubic-bezier(.2,.8,.2,1)}
@keyframes flip{from{opacity:0;transform:translateX(var(--dx,0))}}
.d-close{position:absolute;z-index:3;top:14px;right:14px;width:36px;height:36px;cursor:pointer;
border:1px solid rgba(255,255,255,.15);background:rgba(10,10,12,.6);backdrop-filter:blur(8px)}
.d-fig{margin:0;aspect-ratio:16/9;max-height:48vh;width:100%;overflow:hidden;background:#0d0d0f;position:relative}
.d-fig img{width:100%;height:100%;object-fit:cover;object-position:top center}
.d-fig::after{content:"";position:absolute;inset:auto 0 0 0;height:40%;background:linear-gradient(transparent,#101012)}
.d-body{padding:6px clamp(24px,2.6vw,44px) 44px;display:flex;flex-direction:column;gap:14px}
.d-meta{font-size:12.5px;color:var(--faint)}
.d-meta b{color:var(--a);font-weight:600}
.d-body h2{margin:0;font:600 clamp(28px,2.2vw,40px)/1.1 var(--serif);letter-spacing:-.012em;text-wrap:balance}
.d-why{align-self:flex-start;font-size:12.5px;color:var(--a);border:1px solid color-mix(in oklab,var(--a) 50%,transparent);
padding:3px 10px}
.d-sum{margin:0;font-size:16.5px;line-height:1.6;color:#dddbd6;max-width:68ch}
.d-body h5{margin:10px 0 0;font:500 11px system-ui;text-transform:uppercase;letter-spacing:.16em;color:var(--faint)}
.d-take{margin:0;font-size:15px;line-height:1.6;color:#c4c2bd;border-left:2px solid var(--a);padding-left:14px;max-width:68ch}
.d-pts{margin:0;padding-left:18px;font-size:14.5px;line-height:1.5;color:#bdbbb6;max-width:68ch}
.d-pts li{margin:4px 0}
.d-chips{display:flex;flex-wrap:wrap;gap:6px}
.d-chips a{font-size:12.5px;color:var(--soft);border:1px solid var(--line);padding:4px 11px}
.d-chips a:hover{border-color:var(--a);color:var(--ink)}
.d-acts{display:flex;gap:8px;margin-top:8px}
.btn{flex:1;display:flex;align-items:center;justify-content:center;gap:10px;padding:12px 14px;font-weight:600;font-size:14px;
background:var(--a);color:#0b0b0c}
.btn.ghost{background:transparent;color:var(--ink);border:1px solid var(--line)}
.btn:hover{filter:brightness(1.08)}
.btn kbd{background:rgba(0,0,0,.14);border-color:rgba(0,0,0,.22);color:inherit}
.btn.ghost kbd{background:#1b1b1f;border-color:#2c2c31}

/* footer */
footer.foot{margin-top:4.5rem;padding-top:1.8rem;border-top:1px solid var(--line);display:grid;
grid-template-columns:1.3fr 1fr 1fr;gap:1.6rem 2.5rem;color:var(--faint);font-size:12.5px;line-height:1.65}
.foot .brand{font:500 24px/1.05 var(--serif);color:var(--ink)}
.foot .brand small{display:block;margin-bottom:6px;font:500 10.5px system-ui;letter-spacing:.16em;text-transform:uppercase;
color:var(--faint)}
.foot .brand p{margin:10px 0 0;max-width:34ch;font:13px/1.55 system-ui;color:var(--soft)}
.foot h6{margin:0 0 8px;font:500 10.5px system-ui;letter-spacing:.16em;text-transform:uppercase;color:var(--faint)}
.foot ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:3px;color:var(--soft)}
.foot a,.foot .link{color:var(--soft)}
.foot a:hover,.foot .link:hover{color:var(--ink)}
.foot .link{background:none;border:0;padding:0;cursor:pointer;font:inherit;width:auto;height:auto;font-weight:400}
.foot .prob{color:var(--ink)}
.foot .prob::before{content:"";display:inline-block;width:7px;height:7px;margin-right:7px;background:#d4d1ca;vertical-align:1px}
.foot .fine{grid-column:1/-1;display:flex;justify-content:space-between;align-items:center;gap:1.5rem;padding-top:1.1rem;
border-top:1px solid #19191c;font-size:11.5px}
.top-btn{flex:none;background:none;border:1px solid var(--line);color:var(--soft);padding:6px 12px;cursor:pointer;font:500 12px system-ui}
.top-btn:hover{color:var(--ink);border-color:#3a3a40}

/* read state */
.readcount{color:var(--faint)}
.readcount b{color:var(--ink);font-weight:600}
.tile.seen .ph img{filter:grayscale(.85) brightness(.5);transition:filter .3s ease,transform .6s ease}
.tile.seen:hover .ph img,.tile.seen.cur .ph img,.tile.seen:focus-visible .ph img{filter:none}
.tile.seen h4{color:#9e9c97}
.tile.seen::after{content:"Read";position:absolute;z-index:2;top:8px;left:8px;font:600 10px system-ui;letter-spacing:.12em;
text-transform:uppercase;color:var(--soft);background:rgba(10,10,12,.72);border:1px solid rgba(255,255,255,.12);padding:3px 7px}

/* keyboard: cursor on the page, key caps, the shortcut sheet */
.tile{scroll-margin:18vh 0}
.tile.cur{border-color:var(--a);box-shadow:0 0 0 2px var(--a),0 0 60px -8px var(--a);z-index:1}
.hero.held .bar.on i{background:var(--a)}
kbd{display:inline-grid;place-items:center;min-width:1.75em;height:1.75em;padding:0 .4em;margin:0 1px;
font:600 11px/1 system-ui;color:var(--ink);background:#1b1b1f;border:1px solid #2c2c31;border-bottom-width:2px}
.keys-btn{width:26px;height:26px;border:1px solid var(--line);background:var(--panel);color:var(--soft);cursor:pointer;
font-weight:600}
.keys-btn:hover{color:var(--ink);border-color:#3a3a40}
dialog#keys{outline:none;border:1px solid var(--line);background:#0f0f11;color:var(--ink);padding:30px 34px;width:min(780px,92vw);
box-shadow:0 40px 120px rgba(0,0,0,.7)}
dialog#keys::backdrop{background:rgba(0,0,0,.55);backdrop-filter:blur(4px)}
#keys h3{margin:0 0 20px;font:500 30px/1 var(--serif)}
.kgrid{display:grid;grid-template-columns:1fr 1fr;gap:30px}
#keys h4{margin:0 0 12px;font:500 11px system-ui;text-transform:uppercase;letter-spacing:.16em;color:var(--faint)}
#keys dl{display:grid;grid-template-columns:auto 1fr;gap:9px 16px;margin:0;align-items:center}
#keys dt{white-space:nowrap;color:var(--faint);font-size:12px}
#keys dd{margin:0;color:var(--soft);font-size:13.5px}
.khint{margin:22px 0 0;color:var(--faint);font-size:12px}

@media (max-width:760px){
.wrap{padding:1.25rem 2rem 3rem}
.hero{height:70vh}
.slide .fg{width:100%;-webkit-mask-image:linear-gradient(180deg,#000 35%,transparent 80%);
mask-image:linear-gradient(180deg,#000 35%,transparent 80%)}
.slide .txt{inset:auto 0 0 0;width:100%;padding:24px 18px 22px;background:linear-gradient(transparent,rgba(7,7,8,.92) 35%)}
.bars{left:16px;right:16px}
.packed,.v-scan .packed{grid-template-columns:1fr 1fr;grid-auto-rows:130px}
.v-masonry .grid{columns:2}
.strip{grid-template-columns:1fr 1fr;grid-auto-rows:130px}
.d-panel{top:auto;left:0;width:100vw;height:90dvh;border-left:0;animation-name:slideup}
@keyframes slideup{from{transform:translateY(60px);opacity:0}}
.d-where,.d-keys,.keys-btn{display:none}
.kgrid{grid-template-columns:1fr}
header.top .right{margin-left:0}
footer.foot{grid-template-columns:1fr;margin-top:3rem}
.foot .fine{flex-direction:column;align-items:flex-start}
.day{grid-template-columns:1fr;gap:1rem;padding:1.5rem 0}
.thumbs{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

JS = """
const $$=(s,r=document)=>[...r.querySelectorAll(s)];
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const hero=document.querySelector('.hero');
let heroGo=null,heroPause=()=>{},heroHold=()=>{};
if(hero){
  const slides=$$('.slide',hero),bars=$$('.bar',hero);let i=0,held=false;
  const show=n=>{i=(n+slides.length)%slides.length;
    slides.forEach((s,k)=>s.classList.toggle('on',k===i));
    bars.forEach((b,k)=>{b.classList.toggle('done',k<i);b.classList.remove('on')});
    void bars[i].offsetWidth;bars[i].classList.add('on');
    hero.style.setProperty('--a',slides[i].style.getPropertyValue('--a'))};
  if(!reduce)bars.forEach((b,k)=>b.querySelector('i').addEventListener('animationend',()=>{if(k===i)show(i+1)}));
  bars.forEach((b,k)=>b.addEventListener('click',e=>{e.stopPropagation();show(k)}));
  hero.querySelector('.prev').onclick=e=>{e.stopPropagation();show(i-1)};
  hero.querySelector('.next').onclick=e=>{e.stopPropagation();show(i+1)};
  heroPause=p=>hero.classList.toggle('paused',p||held);
  heroHold=()=>{held=!held;hero.classList.toggle('held',held);heroPause(held)};
  heroGo=el=>show(slides.indexOf(el));
  hero.addEventListener('mouseenter',()=>heroPause(true));hero.addEventListener('mouseleave',()=>heroPause(false));
  document.addEventListener('visibilitychange',()=>heroPause(document.hidden));
  let x0=null;hero.addEventListener('pointerdown',e=>x0=e.clientX);
  hero.addEventListener('pointerup',e=>{if(x0!==null&&Math.abs(e.clientX-x0)>50){show(i+(e.clientX<x0?1:-1));hero.dataset.swiped=1}x0=null});
  show(0);
}

// Story panel, cursor and keyboard. `items` is every story in reading order (hero, strip, grid), taken before
// masonry deals tiles into columns; `tiles` is the subset the page cursor walks.
const dlg=document.getElementById('drawer'),inner=dlg.querySelector('.d-inner'),help=document.getElementById('keys');
const items=$$('[data-id]'),tiles=items.filter(el=>el.classList.contains('tile'));
const themeOf=new Map();
items.forEach(el=>{if(el.classList.contains('slide'))themeOf.set(el,'For you');
  else if(el.closest('.strip'))themeOf.set(el,'While you were away')});
$$('.grid').forEach(g=>{let t=g.dataset.theme||'Front page';[...g.children].forEach(c=>{
  if(c.dataset.id){const tag=c.querySelector('.tag');if(tag)t=tag.textContent;themeOf.set(c,t)}})});
// Read state, per device: stories opened in the panel, or whose article or thread was opened, pruned after 30 days.
const SEEN='hn-daily-seen';let seen={};
try{seen=JSON.parse(localStorage.getItem(SEEN)||'{}')||{}}catch(e){}
const saveSeen=()=>{try{const cut=Date.now()-30*864e5;for(const k in seen)if(seen[k]<cut)delete seen[k];
  localStorage.setItem(SEEN,JSON.stringify(seen))}catch(e){}};
const readCount=document.querySelector('.readcount');
const paint=()=>{let n=0;items.forEach(el=>{const v=!!seen[el.dataset.id];el.classList.toggle('seen',v);if(v)n++});
  if(readCount)readCount.innerHTML=n?'<b>'+n+'</b> of '+items.length+' read':items.length+' unread'};
const markSeen=el=>{if(!el||seen[el.dataset.id])return;seen[el.dataset.id]=Date.now();saveSeen();paint()};
const nextUnread=(list,from)=>{const n=list.length;for(let j=1;j<=n;j++){const el=list[(from+j+n)%n];
  if(!seen[el.dataset.id])return el}return null};
paint();
let cur=null;
const mark=el=>{$$('.cur').forEach(x=>x.classList.remove('cur'));cur=el;el&&el.classList.add('cur')};
const reveal=el=>{if(el.classList.contains('slide')){heroGo&&heroGo(el);hero.scrollIntoView({block:'nearest',behavior:'smooth'})}
  else el.scrollIntoView({block:'center',behavior:'smooth'})};
const open=(el,dir=0)=>{const t=document.getElementById('d-'+el.dataset.id);if(!t)return;mark(el);
  inner.replaceChildren(t.content.cloneNode(true));
  inner.style.setProperty('--dx',dir*28+'px');inner.classList.remove('flip');void inner.offsetWidth;inner.classList.add('flip');
  dlg.style.setProperty('--a',el.style.getPropertyValue('--a'));
  const k=items.indexOf(el);
  dlg.querySelector('.d-theme').textContent=themeOf.get(el)||'';
  dlg.querySelector('.d-count').textContent=(k+1)+' / '+items.length;
  dlg.querySelector('.d-prog i').style.width=((k+1)/items.length*100)+'%';
  if(!dlg.open){dlg.showModal();heroPause(true)}
  markSeen(el);history.replaceState(null,'','#s-'+el.dataset.id);
  inner.scrollTop=0;inner.focus({preventScroll:true});reveal(el)};
items.forEach(el=>{
  el.addEventListener('click',e=>{if(e.target.closest('a.out')){markSeen(el);return}
    if(hero&&hero.dataset.swiped){delete hero.dataset.swiped;return}open(el)});
  // stopPropagation: otherwise the same Enter reaches the page handler with the panel open and opens the article too
  el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();open(el)}})});
dlg.querySelector('.d-close').onclick=()=>dlg.close();
dlg.querySelector('.d-aura').onclick=()=>dlg.close();
dlg.addEventListener('close',()=>{if(!(hero&&hero.matches(':hover')))heroPause(false);
  history.replaceState(null,'',location.pathname+location.search);
  cur&&cur.focus({preventScroll:true})});
help.addEventListener('click',e=>{if(e.target===help)help.close()});
$$('.keys-btn').forEach(b=>b.onclick=()=>help.showModal());

const groupStart=k=>{const t=themeOf.get(items[k]);while(k>0&&themeOf.get(items[k-1])===t)k--;return k};
const nextTheme=k=>{const t=themeOf.get(items[k]);while(k<items.length&&themeOf.get(items[k])===t)k++;return k<items.length?k:0};
const prevTheme=k=>{const s=groupStart(k);return s<k?s:groupStart(s>0?s-1:items.length-1)};
// A real link click opens a new tab everywhere; window.open with noopener replaced the page in some setups.
const go=url=>{if(!url||url==='#')return;const a=document.createElement('a');a.href=url;a.target='_blank';a.rel='noopener';
  a.className='go';document.body.append(a);a.click();a.remove()};
const article=el=>{const t=document.getElementById('d-'+el.dataset.id);
  const a=t&&t.content.querySelector('.btn:not(.ghost)');markSeen(el);go(a&&a.getAttribute('href'))};
const thread=el=>{markSeen(el);go('https://news.ycombinator.com/item?id='+el.dataset.id)};
const point=el=>{if(!el)return;mark(el);el.focus({preventScroll:true});el.scrollIntoView({block:'nearest',behavior:'smooth'})};
const firstVisible=()=>tiles.find(t=>t.getBoundingClientRect().bottom>80)||tiles[0];
// Up/down: the nearest tile above or below, preferring ones that overlap the current tile's column.
const vert=(el,d)=>{const r=el.getBoundingClientRect(),cx=r.left+r.width/2;let best=null,bs=1e9;
  tiles.forEach(t=>{if(t===el)return;const q=t.getBoundingClientRect();if(!q.width)return;
    const dy=d>0?q.top-r.bottom:r.top-q.bottom;if(dy<-2)return;
    const dx=Math.max(0,Math.abs(q.left+q.width/2-cx)-q.width/2),s=dy+dx*3;if(s<bs){bs=s;best=t}});return best};
const follow=sel=>{const a=document.querySelector(sel);if(a)location.href=a.href};
const layout=n=>{const a=$$('.seg a')[n];if(a&&!a.classList.contains('on'))location.href=a.href};
{const m=location.hash.match(/^#s-([0-9]+)$/),el=m&&items.find(x=>x.dataset.id===m[1]);if(el)open(el)}
document.addEventListener('keydown',e=>{
  if(e.metaKey||e.ctrlKey||e.altKey)return;
  const key=e.key.length===1?e.key.toLowerCase():e.key;
  if(help.open){if(key==='?'){e.preventDefault();help.close()}return}
  if(key==='?'){e.preventDefault();help.showModal();return}
  let f=null;
  if(dlg.open&&cur){const k=items.indexOf(cur),n=items.length;
    f={ArrowRight:()=>open(items[(k+1)%n],1),j:()=>open(items[(k+1)%n],1),
       ArrowLeft:()=>open(items[(k-1+n)%n],-1),k:()=>open(items[(k-1+n)%n],-1),
       ']':()=>open(items[nextTheme(k)],1),'[':()=>open(items[prevTheme(k)],-1),
       o:()=>article(cur),Enter:()=>article(cur),c:()=>thread(cur),
       n:()=>{const el=nextUnread(items,k);if(el)open(el,1)}}[key];
  }else{
    const on=cur&&tiles.includes(cur),i=on?tiles.indexOf(cur):-1;
    const step=d=>on?point(tiles[(i+d+tiles.length)%tiles.length]):point(firstVisible());
    f={j:()=>step(1),ArrowRight:()=>step(1),k:()=>step(-1),ArrowLeft:()=>step(-1),
       ArrowDown:on?()=>point(vert(cur,1)||cur):null,ArrowUp:on?()=>point(vert(cur,-1)||cur):null,
       o:on?()=>article(cur):null,c:on?()=>thread(cur):null,n:()=>point(nextUnread(tiles,i)),
       '[':()=>follow('.prev-day'),']':()=>follow('.next-day'),
       '1':()=>layout(0),'2':()=>layout(1),'3':()=>layout(2),
       p:hero?()=>heroHold():null,t:()=>scrollTo({top:0,behavior:'smooth'}),
       Escape:on?()=>{mark(null);document.activeElement.blur()}:null}[key];
  }
  if(f){e.preventDefault();f()}
});
// Packed grids. Every row ends flush with the grid's right edge, and nothing is left hanging.
//
// fill(): the last step for any packed grid. In every row, the single-row tiles between taller tiles are widened
// until the row is full, the extra width going to the highest-scoring tiles first (a fixed tile is never widened).
// A gap with no single-row tile to widen is reported so the 2-row lead beside it can be demoted and placed again.
const fill=(occ,pos,spec,rows,c)=>{
  const at=(r,k)=>(occ[r]||(occ[r]=Array(c).fill(-1)))[k];
  for(let y=0;y<rows;y++){
    let x=0;while(x<c){const o=at(y,x);if(o!==-1&&pos[o].h>1){x+=pos[o].w;continue}
      let e=x;while(e<c&&!(at(y,e)!==-1&&pos[at(y,e)].h>1))e++;
      const ones=[...new Set(occ[y].slice(x,e))].filter(i=>i!==-1).sort((a,b)=>pos[a].k-pos[b].k);
      const used=ones.reduce((s,i)=>s+pos[i].w,0);
      if(used<e-x){
        if(!ones.length){const n=[at(y,x-1),at(y,e)].find(i=>i!==undefined&&i!==-1&&pos[i].h>1);return{bad:n}}
        const grow=ones.filter(i=>!spec[i].fixed),pool=(grow.length?grow:ones).slice().sort((a,b)=>spec[b].wt-spec[a].wt);
        let extra=e-x-used;for(let j=0;extra>0;j=(j+1)%pool.length,extra--)pos[pool[j]].w++;
        let cx=x;ones.forEach(i=>{pos[i].k=cx;cx+=pos[i].w});
        for(let xx=x;xx<e;xx++)occ[y][xx]=-1;ones.forEach(i=>{for(let xx=pos[i].k;xx<pos[i].k+pos[i].w;xx++)occ[y][xx]=i})}
      x=e}}
  return{pos}};
const fits=(occ,c,r0,k0,t)=>{if(k0+t.w>c)return false;
  for(let y=r0;y<r0+t.h;y++){const row=occ[y]||(occ[y]=Array(c).fill(-1));for(let x=k0;x<k0+t.w;x++)if(row[x]!==-1)return false}
  return true};
const put=(occ,pos,t,y,x)=>{for(let yy=y;yy<y+t.h;yy++)for(let xx=x;xx<x+t.w;xx++)occ[yy][xx]=t.i;pos[t.i]={r:y,k:x,w:t.w,h:t.h}};

// Theme grids (bento): every theme has its own grid under a full-width header, and the grid is sized to fill
// whole rows. n stories need n cells; the shortfall to the next full row is made up by turning the best photo
// into a 2x2 lead (3 extra cells, when the group is big enough) and widening tiles (1 extra cell each), photos and
// higher scores first. The grid is then packed densely, so its rows come out exactly full instead of leaving one
// story stretched across a row on its own.
const sizeGroup=(els,c,noLead)=>{
  const it=els.map((el,i)=>({i,wt:+(el.dataset.pts||0),ph:el.dataset.ph==='1',cand:el.dataset.cand==='1'&&!noLead.has(i),
    w:1,h:1,fixed:false}));
  const n=it.length;let need=(c-n%c)%c,wides=need;
  let lead=c>=3?it.find(t=>t.cand):null;
  if(lead){let E=need;while(E<3)E+=c;if(E-3<=n-1){lead.w=2;lead.h=2;wides=E-3}else lead=null}
  const pool=it.filter(t=>t!==lead).sort((a,b)=>(b.ph-a.ph)||(b.wt-a.wt));
  for(let j=0;wides>0&&pool.length;j=(j+1)%pool.length,wides--)pool[j].w=Math.min(c,pool[j].w+1);
  const big=it.filter(t=>t!==lead&&t.w>1).sort((a,b)=>b.wt-a.wt),small=it.filter(t=>t!==lead&&t.w===1);
  return{it,order:[lead,...big,...small].filter(Boolean)}};
const placeGroups=(els,c,noLead)=>{const{it,order}=sizeGroup(els,c,noLead),occ=[],pos=[];let rows=0;
  order.forEach(t=>{let y=0,x=0;while(!fits(occ,c,y,x,t)){if(++x>=c){x=0;y++}}put(occ,pos,t,y,x);rows=Math.max(rows,y+t.h)});
  return fill(occ,pos,it,rows,c)};

// Plain grids (the overnight strip): reading order, then fill().
const placePlain=(els,c)=>{const it=els.map((el,i)=>({i,w:1,h:1,wt:+(el.dataset.pts||0),fixed:false})),occ=[],pos=[];let r=0,k=0,rows=0;
  it.forEach(t=>{let y=r,x=k;while(!fits(occ,c,y,x,t)){if(++x>=c){x=0;y++}}put(occ,pos,t,y,x);rows=Math.max(rows,y+1);
    r=y;k=x+1;if(k>=c){k=0;r++}});
  return fill(occ,pos,it,rows,c)};

const byDoc=(a,b)=>a.compareDocumentPosition(b)&Node.DOCUMENT_POSITION_FOLLOWING?-1:1;
const pack=(g,target,ratio,balance)=>{const els=[...g.children],themed=g.classList.contains('themed');let C=0;
  els.forEach(el=>{if(el.classList.contains('lead'))el.dataset.cand='1'}); // the build's pick; the class itself is set per layout
  const run=()=>{const gap=parseFloat(getComputedStyle(g).columnGap)||0,W=g.clientWidth;
    let c=Math.max(2,Math.round((W+gap)/(target+gap)));
    if(balance)c=Math.ceil(els.length/Math.ceil(els.length/c)); // even rows: 5 cards in 4 columns become 3+2
    g.style.gridAutoRows=Math.round((W-gap*(c-1))/c*ratio)+'px';if(c===C)return;C=c;
    g.style.gridTemplateColumns=`repeat(${c},minmax(0,1fr))`;
    let res;
    if(themed){const noLead=new Set();for(let t=0;t<40;t++){res=placeGroups(els,c,noLead);if(res.pos||res.bad===undefined)break;noLead.add(res.bad)}}
    else res=placePlain(els,c);
    if(!res.pos)return;
    els.forEach((el,i)=>{const p=res.pos[i];el.style.gridArea=`${p.r+1}/${p.k+1}/span ${p.h}/span ${p.w}`;
      el.classList.toggle('lead',p.h>1)});
    // Put the DOM (and so keyboard order) in the order you read the grid: by row, then column.
    els.slice().sort((a,b)=>{const p=res.pos[els.indexOf(a)],q=res.pos[els.indexOf(b)];return p.r-q.r||p.k-q.k}).forEach(el=>g.append(el));
    items.sort(byDoc);tiles.sort(byDoc)};
  run();return run};
const packers=[];
$$('.v-bento .packed').forEach(g=>packers.push(pack(g,460,.68)));
$$('.v-scan .packed').forEach(g=>packers.push(pack(g,250,.6)));
$$('.strip').forEach(g=>packers.push(pack(g,400,.6,true)));
const mason=document.querySelector('.mason');
let dealMason=()=>{};
if(mason){const kids=[...mason.children];let n=0;
  dealMason=()=>{const c=Math.max(2,Math.round(mason.clientWidth/470));if(c===n)return;n=c;
    mason.classList.add('ready');mason.classList.remove('flush');mason.replaceChildren();
    const cols=Array.from({length:c},()=>{const d=document.createElement('div');d.className='col';mason.append(d);return d});
    kids.forEach(k=>cols.reduce((a,b)=>a.offsetHeight<=b.offsetHeight?a:b).append(k));
    mason.classList.add('flush')};
  dealMason()}
let rt;addEventListener('resize',()=>{clearTimeout(rt);rt=setTimeout(()=>{packers.forEach(f=>f());dealMason()},120)});
try{localStorage.setItem('hn-daily-layout',document.body.dataset.v)}catch(e){}
"""


# Links out of the digest (article, thread, shared links) open in a new tab; day and layout links do not.
def _href(url: str | None) -> str:
    return escape(url) if url and url.startswith(("http://", "https://")) else "#"


def _thread(sid: int) -> str:
    return f"https://news.ycombinator.com/item?id={sid}"


def _ago(ts: int, now: float) -> str:
    h = max(0, (now - ts) / 3600)
    return f"{int(h * 60)} min ago" if h < 1 else f"{int(h)} h ago" if h < 36 else f"{int(h / 24)} d ago"


def _info(s: dict, infos: dict) -> dict:
    return infos.get(s.get("image") or "", {"w": 16, "h": 10, "accent": NEUTRAL})


def _meta(s: dict) -> str:
    return (f'<div class="meta"><b>{escape(s["domain"])}</b> · {s["points"]} pts · '
            f'{s["comments"]} comments</div>')


def tile(s: dict, sm: dict | None, infos: dict, cls: str = "", overlay: bool = True,
         tag: tuple[str, str] | None = None) -> str:
    inf = _info(s, infos)
    link = s["url"] or _thread(s["id"])
    if s.get("image"):
        ph = f'<div class="ph"><img loading="lazy" src="{escape(s["image"])}" alt=""></div>'
    else:
        glyph = "\u201c" if s["domain"] == "news.ycombinator.com" else escape(s["domain"][:1].upper())
        ph = f'<div class="ph none"><span class="d">{escape(s["domain"])}</span><span class="g">{glyph}</span></div>'
    summary = f'<p class="sum">{escape(sm["summary"])}</p>' if sm else ""
    tag_html = f'<span class="tag" style="--t:{tag[1]}">{escape(tag[0])}</span>' if tag else ""
    cap = f'<div class="cap">{tag_html}<h4>{escape(s["title"])}</h4>{_meta(s)}{summary}</div>'
    classes = " ".join(c for c in ("tile", "overlay" if overlay else "", "" if s.get("image") else "text", cls) if c)
    return (f'<article class="{classes}" data-id="{s["id"]}" data-pts="{s["points"]}" data-ph="{int(_photogenic(s))}" tabindex="0" '
            f'style="--a:{inf["accent"]};--ar:{inf["w"]}/{inf["h"]}">{ph}{cap}'
            f'<a class="out" target="_blank" rel="noopener" href="{_href(link)}" title="Open the article" aria-label="Open the article">↗</a></article>')


def detail(s: dict, sm: dict | None, now: float, why: str | None) -> str:
    link = s["url"] or _thread(s["id"])
    fig = (f'<figure class="d-fig"><img src="{escape(s["image"])}" alt=""></figure>' if s.get("image")
           else '<div style="height:56px"></div>')
    parts = [
        f'<div class="d-meta"><b>{escape(s["domain"])}</b> · {s["points"]} points · {_ago(s["time"], now)}</div>',
        f'<h2>{escape(s["title"])}</h2>',
    ]
    if why:
        parts.append(f'<div class="d-why">{escape(why)}</div>')
    if sm:
        parts.append(f'<p class="d-sum">{escape(sm["summary"])}</p>')
        if sm.get("hn_take"):
            parts.append(f'<h5>What HN thinks</h5><p class="d-take">{escape(sm["hn_take"])}</p>')
        if sm.get("key_points"):
            parts.append('<h5>Worth knowing</h5><ul class="d-pts">'
                         + "".join(f"<li>{escape(p)}</li>" for p in sm["key_points"]) + "</ul>")
        if sm.get("links"):
            parts.append('<h5>Shared in the thread</h5><div class="d-chips">'
                         + "".join(f'<a target="_blank" rel="noopener" href="{_href(l["url"])}">{escape(l["label"])}</a>' for l in sm["links"])
                         + "</div>")
    elif s.get("description"):
        parts.append(f'<p class="d-sum">{escape(s["description"][:400])}</p>')
    parts.append(f'<div class="d-acts"><a class="btn" target="_blank" rel="noopener" href="{_href(link)}">Open article <kbd>O</kbd></a>'
                 f'<a class="btn ghost" target="_blank" rel="noopener" href="{_thread(s["id"])}">Thread · {s["comments"]} <kbd>C</kbd></a></div>')
    return f'<template id="d-{s["id"]}">{fig}<div class="d-body">{"".join(parts)}</div></template>'


def hero(pins: list[tuple[dict, str]], summaries: dict, infos: dict) -> str:
    slides, bars = [], []
    for s, why in pins:
        inf = _info(s, infos)
        sm = summaries.get(s["id"])
        if s.get("image"):
            img = escape(s["image"])
            visual = f'<img class="bg" src="{img}" alt=""><img class="fg" src="{img}" alt="">'
        else:
            visual = '<div class="none-bg"></div>'
        text = f'<p>{escape(sm["summary"])}</p>' if sm else ""
        slides.append(
            f'<div class="slide" data-id="{s["id"]}" tabindex="0" style="--a:{inf["accent"]}">{visual}'
            f'<div class="txt"><span class="why">{escape(why)}</span><h2>{escape(s["title"])}</h2>{text}'
            f'<div class="meta">{escape(s["domain"])} · {s["points"]} points · {s["comments"]} comments</div>'
            f'<span class="more">Read more</span></div></div>'
        )
        bars.append('<button class="bar" aria-label="Show this story"><i></i></button>')
    return (f'<section class="hero" aria-label="For you">{"".join(slides)}<div class="bars">{"".join(bars)}</div>'
            '<button class="nav prev" aria-label="Previous">‹</button>'
            '<button class="nav next" aria-label="Next">›</button></section>')


def _model_name(model: str | None) -> str:
    """claude-sonnet-5-5 -> Sonnet 5.5"""
    m = re.match(r"claude-([a-z]+)-(\d+)-(\d+)$", model or "")
    return f"{m.group(1).title()} {m.group(2)}.{m.group(3)}" if m else (model or "")


def footer(this: list[str], links: list[str]) -> str:
    """The page foot: what the digest is, facts about this page, ways around, and where the content comes from."""
    col = lambda title, rows: (f'<div><h6>{title}</h6><ul>' + "".join(f"<li>{r}</li>" for r in rows) + "</ul></div>"
                               if rows else "")
    return (
        '<footer class="foot"><div class="brand"><small>Hacker News</small>Daily'
        '<p>The front page every morning, with what the thread thinks. Built at 05:00, for one reader.</p></div>'
        + col("This page", this) + col("Get around", links)
        + '<div class="fine"><span>Stories, points and comments from Hacker News. Summaries and \u201cWhat HN thinks\u201d '
        'are written by Claude from the article and the thread, and can be wrong: open the article before relying on one.'
        '</span><button class="top-btn" type="button" onclick="window.scrollTo({top:0,behavior:\'smooth\'})">'
        '\u2191 Back to top</button></div></footer>'
    )


def page(day: dt.date, stories: list[dict], summaries: dict, layout: dict, missed_ids: list[int],
         earlier: list[dict], days: list[str], stats: str, infos: dict, variant: str = "bento",
         run: dict | None = None) -> str:
    now = dt.datetime.now().timestamp()
    by_id = {s["id"]: s for s in stories}
    used: set[int] = set()
    body: list[str] = []
    overlay = variant != "masonry"
    scan = variant == "scan"  # dense: everything in one grid, headline only, a theme tag on each group's first card

    pins = [(by_id[p["id"]], p["why"]) for p in layout.get("pinned", []) if p["id"] in by_id][:6]
    # Slides with a picture first; a text-only pin still gets its slide, just later.
    pins.sort(key=lambda p: not p[0].get("image"))
    if pins:
        if not scan:
            body.append(hero(pins, summaries, infos))
        used.update(s["id"] for s, _ in pins)

    missed = [by_id[i] for i in missed_ids if i in by_id and i not in used]
    if missed and not scan:
        tiles = "".join(tile(s, summaries.get(s["id"]), infos) for s in missed)
        body.append(f'<h3 class="sec">While you were away <span class="n">{len(missed)}</span></h3>'
                    f'<div class="strip">{tiles}</div>')
        used.update(s["id"] for s in missed)

    groups = []
    if scan:
        if pins:
            groups.append(("For you", [s["id"] for s, _ in pins]))
        if missed:
            groups.append(("While you were away", [s["id"] for s in missed]))
            used.update(s["id"] for s in missed)
    for theme in layout.get("themes", []):
        ids = [i for i in theme["ids"] if i in by_id and i not in used]
        if ids:
            groups.append((theme["name"], ids))
            used.update(ids)
    rest = [s["id"] for s in stories if s["id"] not in used]
    if rest:
        groups.append(("More from the front page" if groups else "Front page", rest))

    flow, sections = [], []
    for name, ids in groups:
        first = next((by_id[i] for i in ids if by_id[i].get("image")), by_id[ids[0]])
        accent = _info(first, infos)["accent"]
        tag = (name, accent) if variant in ("masonry", "scan") else None
        lead = None
        if variant == "bento" and len(ids) > 2:
            cands = [i for i in ids[:5] if _photogenic(by_id[i])]
            if cands:
                lead = max(cands, key=lambda i: by_id[i]["points"])
                ids = [lead] + [i for i in ids if i != lead]
        cards = []
        for j, i in enumerate(ids):
            cls = "lead" if i == lead else ""
            # masonry tags every card (its columns scatter a theme); scan tags only where a theme begins
            cards.append(tile(by_id[i], summaries.get(i), infos, cls, overlay, tag if (not scan or j == 0) else None))
        if variant == "bento":
            # Each theme is its own section: a full-width header (title left, count right) over its own grid.
            n = len(ids)
            sections.append(
                f'<section class="group" style="--a:{accent}"><header class="ghead"><h3 class="gt">{escape(name)}</h3>'
                f'<span class="gc">{n} {"story" if n == 1 else "stories"}</span></header>'
                f'<div class="grid packed themed" data-theme="{escape(name)}">{"".join(cards)}</div></section>'
            )
        else:
            flow.extend(cards)
    total = sum(len(ids) for _, ids in groups)
    heading = f'<h3 class="sec">{"All stories" if scan else "The front page"} <span class="n">{total}</span></h3>'
    if sections:
        body.append(heading + "".join(sections))
    elif flow:
        grid_cls = "grid mason" if variant == "masonry" else "grid packed"
        body.append(heading + f'<div class="{grid_cls}">{"".join(flow)}</div>')

    if earlier:
        items = "".join(
            f'<li><a target="_blank" rel="noopener" href="{_href(s["url"] or _thread(s["id"]))}">{escape(s["title"])}</a>'
            f'<span class="m">{s["points"]} pts · <a target="_blank" rel="noopener" href="{_thread(s["id"])}">{s["comments"]} comments</a></span></li>'
            for s in earlier
        )
        body.append(f'<h3 class="sec">Still up from earlier digests <span class="n">{len(earlier)}</span></h3>'
                    f'<ul class="earlier">{items}</ul>')

    whys = {s["id"]: w for s, w in pins}
    templates = "".join(detail(by_id[i], summaries.get(i), now, whys.get(i)) for i in by_id)

    key = day.isoformat()
    idx = days.index(key) if key in days else -1
    nav = []
    if idx > 0:
        nav.append(f'<a class="prev-day" href="../{days[idx - 1]}/{VARIANTS[variant]}">← {days[idx - 1][5:]}</a>')
    nav.append('<a href="../">All days</a>')
    if 0 <= idx < len(days) - 1:
        nav.append(f'<a class="next-day" href="../{days[idx + 1]}/{VARIANTS[variant]}">{days[idx + 1][5:]} →</a>')
    seg = "".join(f'<a class="{"on" if v == variant else ""}" href="{f}">{v.title()}</a>' for v, f in VARIANTS.items())
    run = run or {}
    this = [f"{len(stories)} stories, {len(missed_ids)} from overnight"]
    if run.get("summarized") is not None:
        this.append(f"{run['summarized']} summarized, {len(layout.get('themes', []))} themes")
    built = stats.rsplit("built ", 1)[-1] if "built " in stats else ""
    this.append(f"Built {day:%a %b} {day.day}" + (f" at {built}" if built else ""))
    if run.get("model"):
        this.append(f"Written by {_model_name(run['model'])}")
    if (run.get("usage") or {}).get("dollars") is not None:
        this.append(f"Cost ${run['usage']['dollars']:.2f}")
    if run.get("problems"):
        this.append('<span class="prob">Problems: ' + escape("; ".join(run["problems"])) + "</span>")
    links = []
    if idx > 0:
        links.append(f'<a href="../{days[idx - 1]}/{VARIANTS[variant]}">\u2190 {dt.date.fromisoformat(days[idx - 1]):%A, %b} {int(days[idx - 1][8:])}</a>')
    if 0 <= idx < len(days) - 1:
        links.append(f'<a href="../{days[idx + 1]}/{VARIANTS[variant]}">{dt.date.fromisoformat(days[idx + 1]):%A, %b} {int(days[idx + 1][8:])} \u2192</a>')
    links.append('<a href="../">All days</a>')
    links.append(" \u00b7 ".join(f'<a href="{f}">{v.title()}</a>' for v, f in VARIANTS.items() if v != variant))
    links.append('<button class="keys-btn link" type="button">Keyboard shortcuts</button>')
    title = day.strftime("%A, %B ") + str(day.day)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>HN Daily · {escape(key)}</title><style>{CSS}</style></head>
<body class="v-{variant}" data-v="{variant}"><div class="wrap"><header class="top">
<h1><a class="home" href="/" title="All days"><small>Hacker News</small>{escape(title)}</a></h1><span class="stats">{escape(stats)}</span>
<div class="right"><span class="readcount" aria-live="polite"></span><nav class="seg" aria-label="Layout">{seg}</nav>{" ".join(nav)}<button class="keys-btn" aria-label="Keyboard shortcuts" title="Keyboard shortcuts (?)">?</button></div></header>
{"".join(body)}{footer(this, links)}</div>
<dialog id="drawer" aria-label="Story"><div class="d-aura" aria-hidden="true">
<div class="d-where"><span class="d-count"></span><span class="d-theme"></span></div>
<div class="d-keys"><span><kbd>←</kbd><kbd>→</kbd> story</span><span><kbd>[</kbd><kbd>]</kbd> theme</span>
<span><kbd>N</kbd> next unread</span><span><kbd>O</kbd> article</span><span><kbd>C</kbd> thread</span><span><kbd>Esc</kbd> close</span><span><kbd>?</kbd> all keys</span></div></div>
<section class="d-panel"><div class="d-prog"><i></i></div><button class="d-close" aria-label="Close">✕</button>
<div class="d-inner" tabindex="-1"></div></section></dialog>
<dialog id="keys" aria-label="Keyboard shortcuts"><h3>Keyboard</h3><div class="kgrid">
<section><h4>Page</h4><dl>
<dt><kbd>J</kbd><kbd>K</kbd> or <kbd>←</kbd><kbd>→</kbd></dt><dd>Move between stories</dd>
<dt><kbd>↑</kbd><kbd>↓</kbd></dt><dd>Move up or down the grid</dd>
<dt><kbd>Enter</kbd></dt><dd>Open the story panel</dd>
<dt><kbd>N</kbd></dt><dd>Next unread story</dd>
<dt><kbd>O</kbd></dt><dd>Open the article</dd>
<dt><kbd>C</kbd></dt><dd>Open the HN thread</dd>
<dt><kbd>[</kbd><kbd>]</kbd></dt><dd>Previous or next day</dd>
<dt><kbd>1</kbd><kbd>2</kbd><kbd>3</kbd></dt><dd>Bento, Masonry, Scan</dd>
<dt><kbd>P</kbd></dt><dd>Pause or play the hero</dd>
<dt><kbd>T</kbd></dt><dd>Back to the top</dd>
<dt><kbd>Esc</kbd></dt><dd>Drop the cursor</dd>
</dl></section>
<section><h4>Story panel</h4><dl>
<dt><kbd>←</kbd><kbd>→</kbd> or <kbd>J</kbd><kbd>K</kbd></dt><dd>Previous or next story</dd>
<dt><kbd>[</kbd><kbd>]</kbd></dt><dd>Previous or next theme</dd>
<dt><kbd>N</kbd></dt><dd>Next unread story</dd>
<dt><kbd>↑</kbd><kbd>↓</kbd> <kbd>Space</kbd></dt><dd>Scroll the write-up</dd>
<dt><kbd>O</kbd> or <kbd>Enter</kbd></dt><dd>Open the article</dd>
<dt><kbd>C</kbd></dt><dd>Open the HN thread</dd>
<dt><kbd>Esc</kbd></dt><dd>Close</dd>
</dl></section></div><p class="khint">Press <kbd>?</kbd> any time to show or hide this.</p></dialog>
{templates}<script>{JS}</script></body></html>"""


def archive(entries: list[dict]) -> str:
    """The front page of the site: one row per day, newest first, with its counts, themes and thumbnails."""
    rows = []
    for e in entries:
        d = dt.date.fromisoformat(e["day"])
        thumbs = "".join(
            f'<a class="th" data-d="{e["day"]}" data-s="{t["id"]}" href="{e["day"]}/#s-{t["id"]}" style="--a:{t["accent"]}">'
            f'<img loading="lazy" src="{e["day"]}/{escape(t["image"])}" alt=""><span>{escape(t["title"])}</span></a>'
            for t in e["thumbs"]
        )
        themes = " · ".join(escape(t) for t in e["themes"][:7])
        rows.append(
            f'<section class="day" data-d="{e["day"]}" data-ids="{",".join(map(str, e["ids"]))}">'
            f'<a class="when" data-d="{e["day"]}" href="{e["day"]}/"><span class="wd">{d:%A}</span>'
            f'<span class="dm">{d:%B} {d.day}</span>'
            f'<span class="st">{e["stories"]} stories <span class="unread"></span></span>'
            f'<span class="tl">{themes}</span></a><div class="thumbs">{thumbs}</div></section>'
        )
    total = sum(e["stories"] for e in entries)
    arch_this = [f"{len(entries)} {'day' if len(entries) == 1 else 'days'}, {total} stories"]
    if entries:
        first = dt.date.fromisoformat(entries[-1]["day"])
        arch_this.append(f"Since {first:%A, %B} {first.day}")
    arch_links = [f'<a href="{entries[0]["day"]}/">Latest day</a>'] if entries else []
    # Links open in the layout last used on a day page; unread counts and dimming come from the same per-device
    # read state the day pages keep.
    js = """
try{const v=localStorage.getItem('hn-daily-layout'),f={masonry:'masonry.html',scan:'scan.html'}[v]||'';
  document.querySelectorAll('a.when').forEach(a=>a.href=a.dataset.d+'/'+f);
  document.querySelectorAll('a.th').forEach(a=>a.href=a.dataset.d+'/'+f+'#s-'+a.dataset.s)}catch(e){}
let seen={};try{seen=JSON.parse(localStorage.getItem('hn-daily-seen')||'{}')||{}}catch(e){}
document.querySelectorAll('.day').forEach(sec=>{const ids=sec.dataset.ids.split(',');
  const left=ids.filter(i=>!seen[i]).length,u=sec.querySelector('.unread');
  u.textContent=left===ids.length?'New':left?left+' unread':'All read';u.classList.toggle('none',!left);
  sec.querySelectorAll('.th').forEach(t=>t.classList.toggle('seen',!!seen[t.dataset.s]))});
"""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>HN Daily</title>
<style>{CSS}</style></head><body class="v-archive"><div class="wrap"><header class="top"><h1><a class="home" href="/" title="All days"><small>Hacker News</small>Daily</a></h1>
<span class="stats">{len(entries)} {"day" if len(entries) == 1 else "days"}</span></header>
<div class="days">{"".join(rows)}</div>{footer(arch_this, arch_links)}</div><script>{js}</script></body></html>"""
