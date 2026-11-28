import html
import streamlit as st

_SKULL_PATH = ("M32 3C16.5 3 7 13.5 7 27c0 8 3.5 14.5 10 18v8c0 2.2 1.8 4 4 4h22c2.2 0 4-1.8 4-4v-8c6.5-3.500 10-10 10-18"
               "C57 13.5 47.500 3 32 3z"
               "M17 29a6 6 0 1 0 12 0a6 6 0 1 0-12 0z"
               "M35 29a6 6 0 1 0 12 0a6 6 0 1 0-12 0z"
               "M32 36l-3.500 8h7z"
               "M25.500 49h1.600v6h-1.600z M31.200 49h1.600v6h-1.600z M36.900 49h1.600v6h-1.600z")


def skull(size: int = 64) -> str:
    return (f'<svg class="skull-svg" width="{size}" height="{size}" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" '
            f'fill="currentColor" fill-rule="evenodd" aria-hidden="true"><path d="{_SKULL_PATH}"/></svg>')


def favicon():
    from PIL import Image, ImageDraw
    n = 128; g = (0, 255, 102); k = (5, 8, 5)
    im = Image.new("RGB", (n, n), k); d = ImageDraw.Draw(im)
    d.ellipse((14, 6, 114, 94), fill=g)
    d.rounded_rectangle((34, 70, 94, 116), radius=8, fill=g)
    d.ellipse((30, 42, 58, 72), fill=k); d.ellipse((70, 42, 98, 72), fill=k)
    d.polygon([(64, 74), (57, 90), (71, 90)], fill=k)
    for x in (51, 63, 75):
        d.rectangle((x, 98, x + 3, 112), fill=k)
    return im


CSS = """
<style>
:root { --bg:#040704; --panel:#0a110b; --ink:#c4f8d3; --dim:#5d9a72; --line:#12361f; --g:#00ff66; --c:#00e5ff; --user:#07140b;
  --glass: rgba(10,26,15,.46); --ring: rgba(0,255,102,.20); }
html, body, .stApp { color: var(--ink); }
.stApp { isolation: isolate; background:
  radial-gradient(1100px 650px at 88% -8%, rgba(0,229,255,.07), transparent 62%),
  radial-gradient(900px 600px at 6% 108%, rgba(0,255,102,.08), transparent 62%), var(--bg); }
[data-testid="stIconMaterial"], .material-symbols-rounded { font-family: "Material Symbols Rounded" !important; }
::selection { background: var(--g); color: #000; }
a { color: var(--g) !important; }

.stApp::before, .stApp::after { content:""; position:fixed; z-index:-1; pointer-events:none; border-radius:50%; filter: blur(70px); }
.stApp::before { width:55vmax; height:55vmax; left:-18vmax; top:-24vmax; background: radial-gradient(circle, rgba(0,255,102,.13), transparent 62%); animation: drift1 26s ease-in-out infinite alternate; }
.stApp::after { width:50vmax; height:50vmax; right:-20vmax; bottom:-22vmax; background: radial-gradient(circle, rgba(0,229,255,.10), transparent 62%); animation: drift2 32s ease-in-out infinite alternate; }
@keyframes drift1 { to { transform: translate(14vmax, 10vmax) scale(1.15); } }
@keyframes drift2 { to { transform: translate(-12vmax, -9vmax) scale(1.2); } }

#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stToolbarActions"], [data-testid="stMainMenu"],
[data-testid="stAppDeployButton"], .stDeployButton { display:none !important; }
header[data-testid="stHeader"] { background: transparent; border-bottom: none; box-shadow: none; }

[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"], [data-testid="stSidebarCollapseButton"] button {
  display:flex !important; visibility:visible !important; opacity:1 !important; color: var(--g) !important; }
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] {
  position: fixed; top: .6rem; left: .6rem; z-index: 10000; background: var(--panel); border: 1px solid var(--g);
  border-radius: 8px; padding: .15rem .35rem; box-shadow: 0 0 14px rgba(0,255,102,.35); }
[data-testid="stExpandSidebarButton"] *, [data-testid="stSidebarCollapsedControl"] *, [data-testid="stSidebarCollapseButton"] * { color: var(--g) !important; fill: var(--g) !important; }

.block-container { max-width: 860px; padding-top: 2.5rem; padding-bottom: 7rem; }

@media (min-width: 641px) { section[data-testid="stSidebar"] { min-width: 270px !important; } }
section[data-testid="stSidebar"] { background: linear-gradient(185deg, rgba(5,16,9,.97), rgba(3,7,4,.99) 70%);
  border-right: 1px solid rgba(0,255,102,.16); box-shadow: 8px 0 50px rgba(0,255,102,.05); }
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding: 2.2rem 1.5rem 1.8rem; }
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] { gap: 1.25rem; min-height: calc(100vh - 9.5rem); min-height: calc(100dvh - 9.5rem); }
[data-testid="stElementContainer"]:has(.side-foot), .element-container:has(.side-foot) { margin-top: auto; }
[data-testid="stPageLink-NavLink"] { border-radius: 12px; color: var(--ink) !important; text-decoration: none; padding: .75rem 1rem;
  border-left: 3px solid transparent; transition: background .25s, transform .25s, box-shadow .25s; }
[data-testid="stPageLink-NavLink"]:hover { background: rgba(0,255,102,.09); transform: translateX(4px); }
[data-testid="stPageLink-NavLink"][aria-current="page"] { background: linear-gradient(90deg, rgba(0,255,102,.18), rgba(0,255,102,.03));
  color: var(--g) !important; border-left: 3px solid var(--g); box-shadow: 0 0 22px rgba(0,255,102,.10); }
[data-testid="stPageLink-NavLink"] p { margin: 0; font-size: .98rem; letter-spacing: .04em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
section[data-testid="stSidebar"] .stButton > button p, section[data-testid="stSidebar"] [data-testid="stExpander"] summary p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.brand { display:flex; white-space:nowrap; align-items:center; gap:.7rem; font-size:1.55rem; font-weight:800; letter-spacing:.04em; margin:.2rem 0 0 .1rem; }
.brand .skull-svg { color: var(--g); filter: drop-shadow(0 0 8px rgba(0,255,102,.9)); animation: pulse 3.2s ease-in-out infinite; }
.brand .word { background: linear-gradient(90deg, var(--g), var(--c)); -webkit-background-clip: text; background-clip: text; color: transparent; }
.tag { color: var(--dim); font-size: .68rem; letter-spacing: .15em; white-space: nowrap; text-transform: uppercase; margin: .1rem 0 1rem .15rem; }

.models { container-type: inline-size; background: var(--glass); border-radius: 16px; padding: 1.1rem 1.1rem .5rem; backdrop-filter: blur(8px);
  box-shadow: inset 0 0 0 1px rgba(0,255,102,.10), 0 10px 40px rgba(0,0,0,.35); }
.m-head { white-space:nowrap; display:flex; justify-content:space-between; align-items:center; font-size:.7rem; letter-spacing:.28em; color: var(--g);
  text-shadow: 0 0 10px rgba(0,255,102,.6); margin-bottom: .9rem; font-weight: 700; }
.m-row { display:flex; align-items:center; gap:.8rem; padding: .7rem 0; }
.m-ico { flex:0 0 auto; width:34px; height:34px; display:grid; place-items:center; border-radius:10px;
  background: rgba(0,255,102,.08); color: var(--g); }
.m-ico svg { width:18px; height:18px; fill: currentColor; }
.m-txt { flex:1 1 auto; min-width:0; }
.m-lab { font-size:.62rem; letter-spacing:.24em; color: var(--dim); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.m-name { font-size:.84rem; color: var(--ink); white-space:normal; overflow-wrap:anywhere; line-height:1.35; font-weight:600; }
.dot { flex:0 0 auto; width:9px; height:9px; border-radius:50%; background: var(--g); box-shadow: 0 0 10px var(--g); }
.dot.load { background:#ffc247; box-shadow: 0 0 10px #ffc247; animation: pulse 1.1s ease-in-out infinite; }
.dot.off { background:#3b5546; box-shadow:none; }
.side-foot { padding: .2rem .1rem 0; }
.side-foot a.pill, .side-foot a.pill:hover, .side-foot a.pill:visited { display:inline-flex; align-items:center; gap:.55rem; padding:.55rem 1.05rem; border-radius:99px; white-space:nowrap;
  background: rgba(0,255,102,.08); color: var(--g) !important; text-decoration: none !important; font-size:.82rem; font-weight:700; letter-spacing:.12em;
  box-shadow: inset 0 0 0 1px rgba(0,255,102,.22); transition: all .25s; }
.side-foot a.pill:hover { background: rgba(0,255,102,.16); box-shadow: inset 0 0 0 1px rgba(0,255,102,.6), 0 0 22px rgba(0,255,102,.25); transform: translateY(-1px); }
.side-foot a.pill svg { width:16px; height:16px; fill: currentColor; flex:0 0 auto; }
@container (max-width: 215px) { .m-ico, .m-lab, .m-head span:last-child { display:none; } .m-row { gap:.5rem; } }

h1, h2, h3 { color: var(--g) !important; font-weight: 700 !important; text-shadow: 0 0 12px rgba(0,255,102,.35); letter-spacing:.02em; }
.hero { text-align:center; margin: 13vh 0 0; animation: rise .7s ease both; }
.hero.compact { margin-top: 3vh; }
.hero .skull { color: var(--g); display:inline-block; filter: drop-shadow(0 0 16px rgba(0,255,102,.8)); margin-bottom:1rem; animation: float 6s ease-in-out infinite; }
.hero.compact .skull { display:none; }
.hero .term { display:inline-block; max-width:100%; font-size:1.3rem; color: var(--ink); white-space:nowrap; overflow:hidden; vertical-align:bottom;
  width: calc(var(--n, 30) * 1ch + 1.2ch); animation: typing 2.4s steps(var(--n, 30)) .2s both; }
.hero .term .p { color: var(--g); text-shadow:0 0 10px rgba(0,255,102,.7); }
.cur { display:inline-block; width:.6em; height:1.1em; background:var(--g); margin-left:4px; vertical-align:-3px; animation: blink 1s steps(1) infinite; box-shadow:0 0 10px var(--g); }
.sub { text-align:center; color: var(--dim); margin-top:.7rem; font-size:.85rem; animation: rise 1s .6s ease both; }
.quote { max-width: 560px; margin: 2.4rem auto 0; text-align:center; color: var(--ink); font-size: 1.02rem; line-height: 1.7; font-style: italic; opacity:.92;
  animation: rise 1.1s .9s ease both; }
.quote::before { content:""; display:block; font-style:normal; font-size:.64rem; letter-spacing:.3em; text-transform:uppercase;
  color: var(--dim); margin-bottom:.7rem; }
.quote span { background: linear-gradient(90deg, var(--g), var(--c)); -webkit-background-clip:text; background-clip:text; color:transparent; font-weight:600; }
@keyframes blink { 50% { opacity: 0; } }
@keyframes typing { from { width: 0; } }
@keyframes float { 50% { transform: translateY(-9px); } }
@keyframes pulse { 50% { opacity:.55; transform: scale(.92); } }
@keyframes rise { from { opacity:0; transform: translateY(12px); } to { opacity:1; transform:none; } }
@keyframes spin { to { transform: rotate(360deg); } }

[data-testid^="stChatMessageAvatar"], [data-testid^="chatAvatarIcon"] { display:none !important; }
[data-testid="stChatMessage"] { background: var(--glass); border-radius: 16px; padding: 1rem 1.3rem; gap: 0; margin: .55rem 0;
  backdrop-filter: blur(6px); animation: rise .4s ease both; }
[data-testid="stChatMessage"]:has([data-testid*="User"]) { background: linear-gradient(90deg, rgba(0,255,102,.13), rgba(0,255,102,.03));
  border-left: 3px solid var(--g); border-radius: 12px; padding: .8rem 1.2rem; }
[data-testid="stChatMessage"]:has([data-testid*="User"]) p:first-child::before { content:"> "; color: var(--g); }
[data-testid="stChatMessage"] p { line-height: 1.65; font-size: .95rem; }

@property --ang { syntax: '<angle>'; initial-value: 0deg; inherits: false; }
@keyframes edge { to { --ang: 360deg; } }
[data-testid="stChatInput"] { border-radius: 16px; border: 1px solid transparent; box-shadow: 0 0 26px rgba(0,255,102,.14);
  background: linear-gradient(#050b06, #050b06) padding-box,
    conic-gradient(from var(--ang), rgba(0,255,102,.12), var(--c), rgba(0,255,102,.12) 38%, var(--g) 62%, rgba(0,255,102,.12)) border-box;
  animation: edge 7s linear infinite; }
[data-testid="stChatInput"]:focus-within { box-shadow: 0 0 36px rgba(0,255,102,.32); }
[data-testid="stChatInput"] textarea { color: var(--g); font-size: .95rem; }
[data-testid="stChatInput"] textarea::placeholder, .stTextArea textarea::placeholder { color: var(--dim); }
[data-testid="stBottom"] > div { background: transparent; }
.stTextArea textarea { border-radius: 16px; border: none; background: var(--glass); color: var(--g); font-size: .95rem; padding: 1rem 1.2rem;
  box-shadow: inset 0 0 0 1px rgba(0,255,102,.10); transition: box-shadow .3s; }
.stTextArea textarea:focus { box-shadow: inset 0 0 0 1px rgba(0,255,102,.55), 0 0 26px rgba(0,255,102,.22); }

[data-testid="stElementContainer"]:has(> [data-testid="stButtonGroup"]), .stElementContainer:has(> [data-testid="stButtonGroup"]) { width: 100% !important; }
[data-testid="stButtonGroup"] { width: 100% !important; background: var(--glass); border-radius: 18px; padding: 6px; backdrop-filter: blur(8px);
  box-shadow: inset 0 0 0 1px rgba(0,255,102,.10); }
[data-testid="stButtonGroup"] [role="radiogroup"], [data-testid="stButtonGroup"] [role="group"], [data-testid="stButtonGroup"] [role="toolbar"] {
  display: flex !important; flex-wrap: nowrap; gap: 6px; width: 100% !important; max-width: 100% !important; }
[data-testid="stButtonGroup"] button { flex: 1 1 0 !important; min-width: max-content !important; max-width: none !important; justify-content: center;
  overflow: visible !important; border: none !important; border-radius: 13px !important; background: transparent !important; color: var(--dim) !important;
  padding: .7rem .9rem; font-weight: 600; letter-spacing: .04em; box-shadow: none !important; transition: all .25s ease; white-space: nowrap; }
[data-testid="stButtonGroup"] button > div, [data-testid="stButtonGroup"] button span { overflow: visible !important; max-width: none !important; }
[data-testid="stButtonGroup"] button p { overflow: visible !important; text-overflow: clip !important; white-space: nowrap !important; max-width: none !important; color: inherit !important; }
[data-testid="stButtonGroup"] button:hover { color: var(--ink) !important; background: rgba(0,255,102,.08) !important; }
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[aria-pressed="true"], [data-testid="stButtonGroup"] button[data-selected="true"] {
  background: linear-gradient(90deg, #00ff66, #00e0a0) !important; color: #031006 !important; box-shadow: 0 0 24px rgba(0,255,102,.38) !important; }

.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  background: rgba(0,255,102,.06); color: var(--g); border: none; border-radius: 12px; letter-spacing:.04em;
  box-shadow: inset 0 0 0 1px rgba(0,255,102,.35); transition: all .25s; }
.stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {
  background: var(--g); color: #000; box-shadow: 0 0 22px rgba(0,255,102,.55); transform: translateY(-1px); }
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primary"] {
  background: linear-gradient(90deg, var(--g), #00e08a); color: #000; font-weight: 700; box-shadow: 0 0 20px rgba(0,255,102,.35); }

[data-testid="stImage"] img { border: none !important; border-radius: 16px; box-shadow: 0 10px 40px rgba(0,255,102,.10);
  transition: transform .35s ease, box-shadow .35s ease; }
[data-testid="stImage"] img:hover { transform: translateY(-4px) scale(1.012); box-shadow: 0 16px 56px rgba(0,255,102,.28); }
[data-testid="stFileUploaderDropzone"] { background: var(--glass); border: none; border-radius: 16px; transition: box-shadow .3s, background .3s;
  box-shadow: inset 0 0 0 1px rgba(0,255,102,.10); }
[data-testid="stFileUploaderDropzone"]:hover { background: rgba(0,255,102,.08); box-shadow: inset 0 0 0 1px rgba(0,255,102,.45), 0 0 26px rgba(0,255,102,.15); }
[data-testid="stExpander"] { border: none; border-radius: 14px; background: var(--glass); box-shadow: inset 0 0 0 1px rgba(0,255,102,.10); }
[data-testid="stForm"] { border: none; padding: 0; }
[data-testid="stCaptionContainer"], .stCaption { color: var(--dim); }
pre, code { background: rgba(2,6,3,.85) !important; border: 1px solid rgba(0,255,102,.10); color: #7dff9b !important; border-radius: 10px; }
hr { border: none; height: 0; }
::-webkit-scrollbar { width: 8px; height: 8px; } ::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(0,255,102,.2); border-radius: 4px; } ::-webkit-scrollbar-thumb:hover { background: var(--g); }

.think { display:flex; align-items:center; gap:.9rem; padding:.7rem .2rem; color: var(--dim); font-size:.9rem; }
.think .orb { position:relative; flex:0 0 auto; width:30px; height:30px; }
.think .orb::before { content:""; position:absolute; inset:0; border-radius:50%; animation: spin 1.1s linear infinite;
  background: conic-gradient(from 0deg, transparent 0 25%, var(--g), var(--c), transparent 75%);
  -webkit-mask: radial-gradient(farthest-side, transparent 62%, #000 66%); mask: radial-gradient(farthest-side, transparent 62%, #000 66%); }
.think .orb::after { content:""; position:absolute; inset:11px; border-radius:50%; background: var(--g); box-shadow: 0 0 14px var(--g); animation: pulse 1.2s ease-in-out infinite; }
.think .bars { display:flex; gap:3px; align-items:center; height:24px; }
.think .bars i { width:3px; height:100%; border-radius:2px; background: linear-gradient(var(--g), var(--c)); animation: eq 1s ease-in-out infinite; }
.think .bars i:nth-child(1){animation-delay:-.9s} .think .bars i:nth-child(2){animation-delay:-.7s} .think .bars i:nth-child(3){animation-delay:-.5s}
.think .bars i:nth-child(4){animation-delay:-.3s} .think .bars i:nth-child(5){animation-delay:-.1s}
@keyframes eq { 0%,100% { transform: scaleY(.2); } 50% { transform: scaleY(1); } }
.think .words { position:relative; height:1.4em; min-width:17ch; color: var(--ink); }
.think .words span { position:absolute; left:0; top:0; opacity:0; white-space:nowrap; animation: words 6s infinite; }
.think .words span:nth-child(2){animation-delay:2s} .think .words span:nth-child(3){animation-delay:4s}
@keyframes words { 0% { opacity:0; transform: translateY(7px); } 5%,30% { opacity:1; transform:none; } 35%,100% { opacity:0; transform: translateY(-7px); } }

.gen { margin: 1.4rem auto; text-align:center; animation: rise .4s ease both; }
.gen-frame { position:relative; height: min(52vh, 480px); max-width:100%; margin: 0 auto; border-radius: 22px; overflow:hidden;
  background: radial-gradient(circle at 30% 25%, rgba(0,255,102,.20), transparent 55%), radial-gradient(circle at 75% 80%, rgba(0,229,255,.18), transparent 55%), #07110a;
  background-size: 160% 160%; animation: flow 7s ease-in-out infinite alternate; box-shadow: 0 0 60px rgba(0,255,102,.16); }
.gen-frame::after { content:""; position:absolute; inset:-30% -60%; background: linear-gradient(105deg, transparent 38%, rgba(160,255,200,.20) 50%, transparent 62%); animation: sweep 2.6s ease-in-out infinite; }
@keyframes flow { to { background-position: 100% 100%; } }
@keyframes sweep { from { transform: translateX(-45%); } to { transform: translateX(45%); } }
.gen-orb { position:absolute; left:50%; top:50%; width:92px; height:92px; margin:-46px 0 0 -46px; z-index:2; }
.gen-orb i { position:absolute; inset:0; border-radius:50%; -webkit-mask: radial-gradient(farthest-side, transparent 78%, #000 80%); mask: radial-gradient(farthest-side, transparent 78%, #000 80%); }
.gen-orb i:nth-child(1) { background: conic-gradient(from 0deg, transparent 30%, var(--g)); animation: spin 1.6s linear infinite; }
.gen-orb i:nth-child(2) { inset:14px; background: conic-gradient(from 180deg, transparent 30%, var(--c)); animation: spin 2.3s linear infinite reverse; }
.gen-orb i:nth-child(3) { inset:30px; background: var(--g); -webkit-mask:none; mask:none; box-shadow: 0 0 30px var(--g); animation: pulse 1.3s ease-in-out infinite; }
.gen-text { margin-top: 1.1rem; font-size: .92rem; letter-spacing:.05em; background: linear-gradient(90deg, var(--dim) 20%, var(--g) 50%, var(--dim) 80%);
  background-size: 200% 100%; -webkit-background-clip:text; background-clip:text; color: transparent; animation: shimmer 2.2s linear infinite; }
@keyframes shimmer { to { background-position: -200% 0; } }
.gen-bar { width: min(420px, 90%); height: 5px; margin: .8rem auto 0; border-radius: 99px; background: rgba(0,255,102,.10); overflow:hidden; }
.gen-bar div { height:100%; border-radius:99px; background: linear-gradient(90deg, var(--g), var(--c)); box-shadow: 0 0 14px var(--g); transition: width .5s ease; }

@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation-duration: .001s !important; animation-iteration-count: 1 !important; } }
@media (max-width: 640px) {
  .block-container { padding: 3.6rem 1rem 7rem; }
  section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding: 1.4rem 1.1rem 1.4rem; }
  [data-testid="stPageLink-NavLink"] { padding: .7rem .85rem; }
  .brand { font-size: 1.35rem; }
  .hero { margin-top: 7vh; }
  .hero.compact { margin-top: 1vh; }
  .hero .skull svg { width: 64px; height: 64px; }
  .hero .term { font-size: 1rem; white-space: normal; width: auto; animation: none; }
  .quote { margin-top: 1.6rem; font-size: .95rem; padding: 0 .4rem; }
  [data-testid="stChatMessage"] { padding: .85rem 1rem; border-radius: 14px; }
  [data-testid="stChatMessage"] p { font-size: .92rem; }
  [data-testid="stButtonGroup"] button { padding: .65rem .5rem; font-size: .86rem; }
  .gen-frame { height: min(44vh, 360px); }
  .gen-orb { width: 72px; height: 72px; margin: -36px 0 0 -36px; }
  .think { gap: .7rem; } .think .words { min-width: 14ch; font-size: .85rem; }
  .stApp::before, .stApp::after { animation: none; filter: blur(48px); }
  [data-testid="stImage"] img:hover { transform: none; }
}
@media (max-width: 380px) { .think .bars { display: none; } .hero .term { font-size: .92rem; } }

</style>
"""


def apply():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title: str, sub: str = "", quote: str = "", compact: bool = False):
    n = len("root@phitzai:~$ " + title)
    st.markdown(f'<div class="hero{" compact" if compact else ""}"><div class="skull">{skull(84)}</div>'
                f'<div class="term" style="--n:{n}"><span class="p">root@phitzai:~$</span> {html.escape(title)}<span class="cur"></span></div></div>'
                + (f'<div class="sub">{html.escape(sub)}</div>' if sub else "")
                + (f'<div class="quote"><span>\u201c{html.escape(quote)}\u201d</span></div>' if quote else ""), unsafe_allow_html=True)


def brand() -> str:
    return (f'<div class="brand">{skull(34)}<span class="word">phitzAI</span></div>')


_ICONS = {
    "chat": "M4 4h16a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H8l-4 4V5a1 1 0 0 1 1-1z",
    "edit": "M3 17.25V21h3.75L17.8 9.94l-3.75-3.75L3 17.25zM20.7 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z",
    "image": "M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z",
}


def models_panel(rows: list) -> str:
    out = []
    ready = all(r[3] != "load" for r in rows)
    for icon, label, repo, state in rows:
        short = repo.split("/")[-1]
        out.append(f'<div class="m-row"><div class="m-ico"><svg viewBox="0 0 24 24"><path d="{_ICONS[icon]}"/></svg></div>'
                   f'<div class="m-txt"><div class="m-lab">{label}</div><div class="m-name" title="{html.escape(repo)}">{html.escape(short)}</div></div>'
                   f'<span class="dot {"" if state == "ready" else state}" title="{ {"ready": "ready", "load": "downloading / loading", "off": "not installed"}[state] }"></span></div>')
    return (f'<div class="models"><div class="m-head"><span>MODELS</span><span>{"READY" if ready else "LOADING"}</span></div>'
            + "".join(out) + "</div>")


AUTHOR_NAME = "PhitzZ"
AUTHOR_URL = "https://github.com/PhitzZ"
_GITHUB = ("M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13"
           "-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15"
           "-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15"
           " 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8z")


def side_foot() -> str:
    return (f'<div class="side-foot"><a class="pill" href="{AUTHOR_URL}" target="_blank" rel="noopener noreferrer" title="{AUTHOR_URL}">'
            f'<svg viewBox="0 0 16 16" aria-hidden="true"><path d="{_GITHUB}"/></svg>{html.escape(AUTHOR_NAME)}</a></div>')


def thinking(words=("thinking", "working it out", "writing the answer")) -> str:
    w = "".join(f"<span>{html.escape(x)}</span>" for x in list(words)[:3])
    return (f'<div class="think"><div class="orb"></div><div class="bars"><i></i><i></i><i></i><i></i><i></i></div>'
            f'<div class="words">{w}</div></div>')


def image_loader(frac: float, text: str, ratio: str = "1/1") -> str:
    pct = int(min(max(frac, 0.0), 1.0) * 100)
    return (f'<div class="gen"><div class="gen-frame" style="aspect-ratio:{html.escape(ratio)}">'
            f'<div class="gen-orb"><i></i><i></i><i></i></div></div>'
            f'<div class="gen-text">{html.escape(text)}</div><div class="gen-bar"><div style="width:{pct}%"></div></div></div>')