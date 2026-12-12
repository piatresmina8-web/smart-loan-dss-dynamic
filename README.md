# Smart Loan Approval DSS

    pip install -r requirements.txt
    streamlit run app.py

## Interface layer (added on top of the unchanged AHP / TOPSIS logic)

| File | What it does |
|---|---|
| `ui.py` | Plotly theme, floating financial background, robot hook, home cards, Battle of Alternatives |
| `assets/theme.css` | The single design system (palette tokens, cards, tabs, buttons, hover/selected states) |
| `assets/fx.js` | "Fin" the robot assistant (states: wave / think / celebrate / alert) and the confetti |
| `assets/battle.html` | Battle of Alternatives: podium, animated score cards, head-to-head compare |
| `.streamlit/config.toml` | Streamlit theme colours matching the palette |

`manage.py` holds the dynamic criteria / alternatives state and editing controls (2 to 10 criteria).
Results appear after pressing **Calculate** and are cleared when inputs change.

`ahp.py` and `topsis.py` are unchanged. The Battle reads the same `table`, `details` and
`scores` that the Results and Final tabs use, so rankings and winners always match them.
Animations respect the operating system's "reduce motion" setting.
