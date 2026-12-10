"""Central Streamlit design system for the SmartFulfill command UI."""

CSS = r'''
<style>
:root{--sf-bg:#07111f;--sf-panel:#0e1c2d;--sf-raised:#12243a;--sf-border:rgba(132,171,207,.18);--sf-text:#e7f2ff;--sf-muted:#93a9c1;--sf-cyan:#42d7f5;--sf-blue:#64a9ff;--sf-violet:#a78bfa;--sf-green:#47d7a0;--sf-amber:#ffc66d;--sf-red:#ff778c}
.stApp{color:var(--sf-text);background:radial-gradient(ellipse at 78% -18%,rgba(23,70,112,.22),transparent 42%),var(--sf-bg);animation:sf-enter .24s ease-out}
@keyframes sf-enter{from{opacity:.72}to{opacity:1}}
header[data-testid="stHeader"]{background:rgba(7,17,31,.86)}
.block-container{max-width:1600px;padding:1.55rem 2.2rem 3rem}
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#091626 0%,#0a1a2d 58%,#0b1e34 100%);border-right:1px solid var(--sf-border)}
section[data-testid="stSidebar"]>div{padding-top:1.5rem}
section[data-testid="stSidebar"] h1{color:#f4f9ff;font-size:1.36rem;letter-spacing:.035em;margin-bottom:.1rem}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p{color:#8ea6c0;font-size:.73rem;letter-spacing:.12em;text-transform:uppercase}
section[data-testid="stSidebar"] [data-testid="stRadio"]>label{color:#88a1bb;font-size:.76rem;letter-spacing:.1em;text-transform:uppercase;margin:.4rem 0 .65rem}
section[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"]{gap:.22rem}
section[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label{border:1px solid transparent;border-radius:10px;padding:.58rem .65rem;margin:0;transition:background .16s ease,border-color .16s ease,transform .16s ease}
section[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label:hover{background:rgba(56,111,164,.16);border-color:rgba(112,169,219,.18);transform:translateX(2px)}
section[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label:has(input:checked){background:linear-gradient(100deg,rgba(37,161,198,.2),rgba(89,125,202,.12));border-color:rgba(66,215,245,.35);box-shadow:inset 2px 0 0 var(--sf-cyan)}
section[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] label p{color:#c7d9ec;font-size:.88rem;font-weight:550}
section[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p{color:#f0fbff}
section[data-testid="stSidebar"] hr{border-color:var(--sf-border);margin:1rem 0}
.sf-page-kicker{color:#65e4f5!important;font-size:.7rem;font-weight:700;letter-spacing:.16em;text-transform:uppercase;margin:.2rem 0 .32rem}
h1,h2,h3,h4{color:#eff7ff;letter-spacing:-.018em}
h1{font-size:clamp(1.8rem,2.6vw,2.45rem);font-weight:680;margin-bottom:.16rem}
h2{font-size:1.34rem;font-weight:630;margin-top:1.45rem}
h3{font-size:1.04rem;font-weight:620}
p,label,[data-testid="stCaptionContainer"] p{color:var(--sf-muted)}
[data-testid="stCaptionContainer"] p{font-size:.86rem;line-height:1.55}
[data-testid="stMetric"]{background:linear-gradient(145deg,rgba(18,36,58,.98),rgba(12,27,44,.98));border:1px solid var(--sf-border);border-radius:13px;padding:1rem 1.08rem;box-shadow:0 8px 24px rgba(0,0,0,.13);transition:transform .16s ease,border-color .16s ease;min-height:98px}
[data-testid="stMetric"]:hover{transform:translateY(-2px);border-color:rgba(66,215,245,.36)}
[data-testid="stMetricLabel"] p{color:#9bb1c8;font-size:.78rem;font-weight:550}
[data-testid="stMetricValue"]{color:#f0f8ff;font-size:1.55rem}
[data-testid="stMetricDelta"]{color:var(--sf-cyan)}
div.stButton>button,div[data-testid="stFormSubmitButton"]>button{color:#eaf8ff;background:linear-gradient(180deg,#183651,#122a43);border:1px solid rgba(104,161,209,.32);border-radius:9px;font-weight:600;min-height:2.45rem;transition:transform .15s ease,border-color .15s ease,box-shadow .15s ease}
div.stButton>button:hover,div[data-testid="stFormSubmitButton"]>button:hover{color:#fff;border-color:rgba(66,215,245,.65);box-shadow:0 0 18px rgba(66,215,245,.13);transform:translateY(-1px)}
div.stButton>button:focus-visible,div[data-testid="stFormSubmitButton"]>button:focus-visible{outline:2px solid var(--sf-cyan);outline-offset:2px}
div.stButton>button[kind="primary"],div[data-testid="stFormSubmitButton"]>button[kind="primary"]{color:#06131e;background:linear-gradient(110deg,#58e0ee,#7db7ff);border-color:transparent;font-weight:720}
div[data-testid="stTextInput"] input,div[data-testid="stNumberInput"] input,div[data-testid="stDateInput"] input,div[data-testid="stTextArea"] textarea{color:var(--sf-text);background:#0c1b2d;border:1px solid var(--sf-border);border-radius:9px}
div[data-baseweb="select"]>div{color:var(--sf-text);background:#0c1b2d;border-color:var(--sf-border);border-radius:9px}
div[data-testid="stCheckbox"] label,div[data-testid="stRadio"] label{color:#c3d5e8}
div[data-testid="stDataFrame"],div[data-testid="stTable"]{background:#0d1c2e;border:1px solid var(--sf-border);border-radius:11px;overflow:hidden}
div[data-testid="stPlotlyChart"],div[data-testid="stVegaLiteChart"]{background:rgba(12,27,44,.72);border:1px solid var(--sf-border);border-radius:13px;padding:.35rem;overflow:hidden}
details[data-testid="stExpander"]{background:rgba(13,29,47,.74);border:1px solid var(--sf-border);border-radius:11px}
details[data-testid="stExpander"] summary{color:#d8eaff}
div[data-testid="stAlert"]{border-radius:10px;border:1px solid var(--sf-border)}
div[data-testid="stProgress"]>div>div{background:linear-gradient(90deg,var(--sf-cyan),var(--sf-violet))}
.sf-system-card{display:flex;flex-direction:column;gap:.32rem;padding:.85rem .9rem;margin:.3rem 0 .8rem;background:linear-gradient(145deg,rgba(18,39,61,.85),rgba(12,27,44,.88));border:1px solid var(--sf-border);border-radius:11px}
.sf-system-row{display:flex;align-items:center;gap:.48rem;color:#e9f5ff;font-size:.86rem;font-weight:620}
.sf-system-meta{color:#8fa8c2;font-size:.74rem;padding-left:1.14rem}
.sf-status-dot{width:.62rem;height:.62rem;border-radius:50%;display:inline-block;background:#8293a7;box-shadow:0 0 9px currentColor}
.sf-status-running{color:var(--sf-green);background:var(--sf-green)}
.sf-status-paused{color:var(--sf-amber);background:var(--sf-amber)}
.sf-status-stopped{color:#8293a7;background:#8293a7}
@media(max-width:900px){.block-container{padding:1.05rem 1rem 2rem}[data-testid="stMetric"]{padding:.78rem;min-height:84px}[data-testid="stMetricValue"]{font-size:1.28rem}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}
</style>
'''
