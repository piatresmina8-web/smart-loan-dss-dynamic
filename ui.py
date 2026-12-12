"""Presentation layer for the Smart Loan Approval DSS.

Everything in this file is visual: theme, floating background, robot assistant,
cards and the Battle of Alternatives. It only READS the results produced by
ahp.py / topsis.py / app.py - it never calculates or changes a score.
"""
import html as htmllib
import json
import random
from pathlib import Path
from urllib.parse import quote

import plotly.graph_objects as go
import plotly.io as pio
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

ASSETS = Path(__file__).parent / "assets"

# ---- one palette for the whole app (mirrors :root in assets/theme.css) ----
PALETTE = ["#6657D9", "#6F8DE8", "#B9ACF5", "#8FA2F2", "#A9C0F5", "#D3CBFA", "#4C5BC4"]
NAVY, MUTED, GRID = "#241E5A", "#6B6694", "#E6E1FF"


def _embed(html, height):
    """st.iframe on current Streamlit (components.v1.html is being removed); older versions fall back."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:  # Streamlit < 1.5x
        components.html(html, height=900 if height == "content" else height)


def _read(name):
    return (ASSETS / name).read_text(encoding="utf-8")


# ------------------------------------------------------------------ plotly
def setup_plotly():
    pio.templates["dss"] = go.layout.Template(layout=dict(
        colorway=PALETTE,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, Inter, system-ui, sans-serif", color=NAVY),
        title=dict(font=dict(size=17, color=NAVY)),
        xaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID, tickfont=dict(color=MUTED)),
        yaxis=dict(gridcolor=GRID, linecolor=GRID, zerolinecolor=GRID, tickfont=dict(color=MUTED)),
        legend=dict(font=dict(color=NAVY), bgcolor="rgba(255,255,255,0)"),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#D3CBFA", font=dict(color=NAVY)),
        bargap=0.28,
    ), data=dict(bar=[go.Bar(marker=dict(cornerradius=8), textfont=dict(color=NAVY))]))
    pio.templates.default = "dss"
    px.defaults.template = "dss"


# -------------------------------------------------------- floating background
_ICONS = {
    "coin": "<circle cx='12' cy='12' r='9'/><circle cx='12' cy='12' r='6'/><path d='M12 8v8M14.4 9.9c0-.9-1-1.5-2.4-1.5s-2.4.6-2.4 1.5 1 1.4 2.4 1.6 2.4.7 2.4 1.6-1 1.5-2.4 1.5-2.4-.6-2.4-1.5'/>",
    "bill": "<rect x='2' y='6' width='20' height='12' rx='2'/><circle cx='12' cy='12' r='3'/><circle cx='6' cy='12' r='.8'/><circle cx='18' cy='12' r='.8'/>",
    "bank": "<path d='M3 10 12 4l9 6z'/><path d='M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 20h18'/>",
    "card": "<rect x='2' y='5' width='20' height='14' rx='2'/><path d='M2 10h20M6 15h4'/>",
    "chart": "<path d='M3 3v18h18'/><path d='m7 15 4-5 3 3 5-7M15 6h4v4'/>",
    "piggy": "<ellipse cx='11' cy='12.5' rx='7.5' ry='5.5'/><path d='M8 7.4 7 4.5l3.2 1.3'/><rect x='17.6' y='10.8' width='3.6' height='3.2' rx='1'/><path d='M7.5 17.5V20M14.5 17.5V20M9.5 9.2h3.6M3.5 11.5c-1.4-.5-2 0-2 1.2'/><circle cx='15.3' cy='11.2' r='.6'/>",
    "dollar": "<text x='12' y='19.5' font-size='23' font-weight='700' font-family='Georgia,serif' text-anchor='middle' fill='black' stroke='none'>$</text>",
    "percent": "<text x='12' y='19' font-size='21' font-weight='700' font-family='Georgia,serif' text-anchor='middle' fill='black' stroke='none'>%</text>",
}


def _mask(name):
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='black' "
           f"stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'>{_ICONS[name]}</svg>")
    return f"url('data:image/svg+xml,{quote(svg)}')"


def _fx_layer():
    """20 slow, translucent items on a jittered grid so they never clump."""
    rnd = random.Random(11)
    names = list(_ICONS)
    colors = ["#8FA2F2", "#B9ACF5", "#6F8DE8"]
    cells = [(c, r) for r in range(4) for c in range(5)]
    rnd.shuffle(cells)
    items = []
    for i, (c, r) in enumerate(cells):
        size = rnd.choice([26, 32, 40, 48, 58])
        depth = size / 58
        items.append(
            f'<span class="fx" style="--x:{c * 20 + rnd.randint(1, 15)}%;--y:{r * 25 + rnd.randint(1, 18)}%;'
            f'--s:{size}px;--c:{colors[i % 3]};--o:{0.10 + 0.08 * depth:.2f};--m:{_mask(names[i % len(names)])};'
            f'--d:{rnd.randint(22, 44)}s;--dl:-{rnd.randint(0, 30)}s;--dx:{rnd.randint(-70, 70)}px;--dy:{rnd.randint(-90, 90)}px;'
            f'--r0:{rnd.randint(-18, 18)}deg;--r1:{rnd.randint(-30, 30)}deg"></span>')
    return '<div class="fx-layer" aria-hidden="true">' + "".join(items) + "</div>"


def setup():
    """Call once, right after st.set_page_config()."""
    setup_plotly()
    st.markdown(f"<style>{_read('theme.css')}</style>\n{_fx_layer()}", unsafe_allow_html=True)


# ------------------------------------------------------------------ robot
def robot(ctx):
    """Installs (once) and updates the floating assistant. ctx is plain status data."""
    js = _read("fx.js")
    html = (
        "<script>(function(){"
        "var p;try{p=window.parent;p.document.body;}catch(e){return;}"
        f"var src={_js_str(js)};"
        "if(!p.__finbot){var s=p.document.createElement('script');s.id='finbot-js';s.textContent=src;p.document.body.appendChild(s);}"
        "else if(p.__finbot.v!==(src.match(/VERSION = \"([^\"]+)\"/)||[])[1]){var o=p.document.getElementById('finbot-js');"
        "if(o)o.remove();var s2=p.document.createElement('script');s2.id='finbot-js';s2.textContent=src;p.document.body.appendChild(s2);}"
        f"if(p.__finbot)p.__finbot.update({_js_str(ctx)});"
        "})();</script>")
    with st.container(key="fb_helper"):  # keeps the 1px helper frame out of the layout
        _embed(html, 1)


def _js_str(value):
    """JSON literal that is safe to embed inside an inline <script>."""
    return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


# ------------------------------------------------------------- home cards
_I = {
    "income": "<path d='M3 7h15a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3z'/><path d='M3 7l2-3h11'/><circle cx='16.5' cy='14' r='1.2'/>",
    "repay": "<path d='M3 12a9 9 0 0 1 15.5-6.2L21 8'/><path d='M21 3v5h-5'/><path d='M21 12a9 9 0 0 1-15.5 6.2L3 16'/><path d='M3 21v-5h5'/>",
    "loan": "<path d='M3 10 12 4l9 6z'/><path d='M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 20h18'/>",
    "debt": "<rect x='2' y='5' width='20' height='14' rx='2'/><path d='M2 10h20M6 15h4'/>",
    "edit": "<path d='M12 20h9'/><path d='M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z'/>",
    "tune": "<path d='M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0'/><circle cx='16' cy='6' r='2'/><circle cx='10' cy='12' r='2'/><circle cx='18' cy='18' r='2'/>",
    "trophy": "<path d='M8 4h8v6a4 4 0 0 1-8 0z'/><path d='M8 6H4c0 4 2 6 4 6M16 6h4c0 4-2 6-4 6M12 14v4M8 20h8'/>",
}


def _svg(name):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{_I[name]}</svg>'


def home_cards(criteria):
    """criteria: [(source, name, type, description)] as currently defined by the user."""
    icons = {"income": "income", "repayment": "repay", "loan": "loan", "debt": "debt"}
    crit = [(icons.get(src, "tune"), htmllib.escape(name), ty, ty.lower(), desc)
            for src, name, ty, desc in criteria]
    steps = [
        ("edit", "1", "Add or edit applicants."),
        ("tune", "2", "Manage criteria and compare them."),
        ("trophy", "3", "Press Calculate, then read the results and recommendation."),
    ]
    c = "".join(
        f'<div class="dss-card" tabindex="0"><div class="dss-ico">{_svg(i)}</div><h4>{t.replace("_", " ")}</h4><p>{d}</p>'
        f'<span class="dss-chip {k}">{ty}</span></div>' for i, t, ty, k, d in crit)
    s = "".join(
        f'<div class="dss-card" tabindex="0"><div class="dss-step-n">{n}</div><p style="color:#241E5A;font-weight:600">{d}</p></div>'
        for _, n, d in steps)
    st.markdown("#### Decision criteria")
    st.markdown(f'<div class="dss-grid">{c}</div>', unsafe_allow_html=True)
    st.markdown("#### How it works")
    st.markdown(f'<div class="dss-grid">{s}</div>', unsafe_allow_html=True)


# --------------------------------------------------------- battle of alternatives
def _num(x):
    return float(x)


def battle(table, details, scores, weights, criteria, consistent, max_ratio, basis, a, t, raw, directions):
    """Renders the Battle of Alternatives from the app's own, already-computed results."""
    det = details.set_index("Applicant")
    sc = scores.set_index("Applicant")
    values = raw.set_index("Applicant")
    apps = []
    for _, r in table.iterrows():
        n = r.Applicant
        apps.append(dict(
            name=str(n), ahp=_num(r.AHP_Score), ahpRank=int(r.AHP_Rank), topsis=_num(r.Closeness),
            topsisRank=int(r.TOPSIS_Rank), eligible=bool(r.Eligible),
            income=_num(det.loc[n, "Income"]), loan=_num(det.loc[n, "Loan_Amount"]),
            ratio=_num(det.loc[n, "Repayment_Ratio"]), debtRatio=_num(det.loc[n, "Existing_Debt_Ratio"]),
            parts={c: _num(sc.loc[n, c] * weights[c]) for c in criteria},
            values={c: _num(values.loc[n, c]) for c in criteria}))
    first = lambda df: str(df[df.Eligible].Applicant.iloc[0]) if df.Eligible.any() else None
    data = dict(
        applicants=apps, criteria=list(criteria), directions=directions, basis=basis, maxRatio=float(max_ratio), consistent=bool(consistent),
        order={m: [str(x) for x in table.sort_values(f"{m}_Rank").Applicant] for m in ("AHP", "TOPSIS")},
        tops=dict(AHP=first(a), TOPSIS=first(t)))
    html = _read("battle.html").replace("__DATA__", _js_str(data))
    _embed(html, "content")
