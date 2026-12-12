"""Smart Loan Approval DSS - Streamlit interface. Run: streamlit run app.py"""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from ahp import ahp_weighted_sum, run_ahp
from topsis import apply_eligibility, run_topsis
import manage
import ui

COLS = ["Applicant", "Income", "Loan_Amount", "Term_Months", "Existing_Debt_Pay"]


def installment(loan, months, rate):
    r = rate / 1200
    pay = loan / months if r == 0 else loan * r / (1 - (1 + r) ** -months)
    return float(np.round(pay / 10) * 10)


def band(x, limits):  # 5 for the first (best) band, down to 1
    return 5 - sum(x > t for t in limits)


def build(d, rate, criteria, alts):
    d = d.copy()
    d["New_Installment"] = [installment(l, t, rate) for l, t in zip(d.Loan_Amount, d.Term_Months)]
    d["Repayment_Ratio"] = (d.New_Installment / d.Income * 100).round(1)
    d["Existing_Debt_Ratio"] = (d.Existing_Debt_Pay / d.Income * 100).round(1)
    bands = {
        "income": lambda x: 1 + sum(x >= t for t in (8000, 15000, 25000, 40000)),
        "repayment": lambda x: band(x, (10, 20, 30, 40)),
        "loan": lambda x: band(x, (50000, 100000, 200000, 350000)),
        "debt": lambda x: band(x, (10, 20, 30, 40)),
    }
    raw = pd.DataFrame({"Applicant": d.Applicant})  # real values for TOPSIS
    scores = raw.copy()                             # 1-5 scores for AHP
    for c in criteria:
        if c["source"] == "custom":
            values = pd.Series([a["values"][c["id"]] for a in alts], index=d.index, dtype=float)
            limits = c["limits"]
            to_score = ((lambda x: 1 + sum(x >= t for t in limits)) if c["type"] == "Benefit"
                        else (lambda x: band(x, limits)))
        else:
            values = d[manage.BUILT_IN[c["source"]][2]]
            to_score = bands[c["source"]]
        raw[c["name"]] = values
        scores[c["name"]] = values.map(to_score)
    return d, raw, scores


def check(d):
    errors = []
    if len(d) < 2:
        errors.append("Enter at least 2 applicants.")
    if d.isna().any().any() or (d.Applicant.astype(str).str.strip() == "").any():
        errors.append("Fill in every field.")
    elif d.Applicant.duplicated().any():
        errors.append("Applicant names must be unique.")
    elif (d[["Income", "Loan_Amount", "Term_Months"]] <= 0).any().any() or (d.Existing_Debt_Pay < 0).any():
        errors.append("Income, loan and term must be above 0; debt cannot be negative.")
    return errors


def chart(df, x, y, title, **kw):
    fig = px.bar(df, x=x, y=y, title=title, **kw)
    st.plotly_chart(fig, width="stretch")


st.set_page_config(page_title="Smart Loan Approval DSS", page_icon="🏦", layout="wide")
ui.setup()  # design system, floating background, plotly theme
manage.init()
manage.show_messages()

with st.sidebar:
    st.header("Settings")
    rate = st.number_input("Annual interest rate (%)", 0.0, 100.0, 27.0, 0.5)
    max_ratio = st.number_input("Max installment / income (%)", 1.0, 100.0, 40.0, 1.0,
                                help="Bank eligibility rule. It applies even if you remove a criterion.")
    basis = st.radio("Final recommendation follows", ["TOPSIS", "AHP"])

criteria, alts = st.session_state.crit, st.session_state.alts
CRIT = manage.names()
edited = pd.DataFrame([[x["name"], x["income"], x["loan"], x["term"], x["debt"]] for x in alts], columns=COLS)
errors = check(edited) + manage.custom_errors()

# Results exist only for the exact inputs that were calculated.
current = manage.signature(rate, max_ratio)
if st.session_state.calculated != current:
    st.session_state.calculated = None


def calculate():
    st.session_state.calculated = current


ready = not errors and st.session_state.calculated == current

with st.sidebar:
    st.button("🧮 Calculate", type="primary", width="stretch", on_click=calculate, disabled=bool(errors))
    manage.reset_button()

st.title("🏦 Smart Loan Approval DSS")
home, inputs, weights_tab, results, battle_tab, final = st.tabs(
    ["Home", "Loan Applications", "Criteria Weights", "Results", "🏆 Battle of Alternatives", "Final Recommendation"])

with home:
    st.subheader("System introduction")
    st.write("This system helps a CIB loan manager rank personal loan applicants fairly and quickly. "
             "AHP derives the criteria weights and scores applicants on 1-5 bands. TOPSIS ranks them "
             "on real values by their closeness to the ideal applicant.")
    ui.home_cards([(c["source"], c["name"], c["type"],
                    manage.BUILT_IN[c["source"]][3] if c["source"] in manage.BUILT_IN
                    else "Your own criterion, entered for each applicant.") for c in criteria])
    st.info("Sample data is illustrative. The output supports the manager's decision and does not replace it.")

with inputs:
    manage.alternatives_manager()
    st.button("🧮 Calculate results", key="calc_inputs", type="primary", on_click=calculate,
              disabled=bool(errors))

with weights_tab:
    manage.criteria_manager()
    manage.comparisons()
    ahp = run_ahp(manage.judgments(), CRIT)
    w = ahp["weights"]
    st.subheader("3. Weights and consistency")
    st.metric("Consistency ratio (CR)", f"{ahp['CR']:.4f}",
              help="Measures whether your comparisons contradict each other. Below 0.10 is acceptable.")
    if ahp["consistent"]:
        st.success("Judgments are consistent (CR < 0.10).")
    else:
        st.error("Judgments are inconsistent (CR ≥ 0.10). Revise the comparisons.")
    st.dataframe(ahp["matrix"].round(3), width="stretch")
    chart(w.rename_axis("Criterion").reset_index(), "Criterion", "Weight", "Criteria weights", text_auto=".3f")
    st.button("🧮 Calculate results", key="calc_weights", type="primary", on_click=calculate,
              disabled=bool(errors))

if not ready:
    if errors:
        for tab in (inputs, weights_tab, results, battle_tab, final):
            tab.error("\n\n".join(errors))
    else:
        for tab in (results, battle_tab, final):
            with tab:
                st.info("Press Calculate to see results for your current inputs.")
                st.button("🧮 Calculate", key=f"calc_tab_{(results, battle_tab, final).index(tab)}",
                          type="primary", on_click=calculate)
    ui.robot(dict(ready=False, pending=not errors, n=len(edited), cr=float(ahp["CR"]),
                  consistent=bool(ahp["consistent"]), winner=None, basis=basis))
    st.stop()

details, raw, scores = build(edited, rate, criteria, alts)
# weights are passed by position so that user-chosen names are never re-mapped
topsis = run_topsis(raw, w.values, [c["type"] for c in criteria], CRIT)
t = apply_eligibility(topsis["ranking"], details, max_ratio)
a = ahp_weighted_sum(scores, w)
ratio = details.set_index("Applicant").Repayment_Ratio
a["Eligible"] = a.Applicant.map(ratio) <= max_ratio

table = (a[["Applicant", "AHP_Score", "Rank", "Eligible"]].rename(columns={"Rank": "AHP_Rank"})
         .merge(t[["Applicant", "Closeness", "Rank"]].rename(columns={"Rank": "TOPSIS_Rank"}))
         .sort_values(f"{basis}_Rank"))

with results:
    st.subheader("Ranking table")
    st.dataframe(table, width="stretch", hide_index=True)
    left, right = st.columns(2)
    with left:
        chart(a, "Applicant", "AHP_Score", "AHP score (out of 5)", text_auto=".2f")
    with right:
        chart(t, "Applicant", "Closeness", "TOPSIS closeness (0 to 1)", text_auto=".3f")
    parts = pd.DataFrame([{"Applicant": s["Applicant"], "Criterion": c, "Points": s[c] * w[c]}
                          for s in scores.to_dict("records") for c in CRIT])
    chart(parts, "Applicant", "Points", "What makes up each AHP score", color="Criterion")
    uses_debt = any(c["source"] == "debt" for c in criteria)
    shown = details if uses_debt else details.drop(columns=["Existing_Debt_Pay", "Existing_Debt_Ratio"])
    for title, df in [("Calculated ratios", shown), ("Criteria values (TOPSIS input)", raw), ("1-5 scores (AHP)", scores),
                      ("TOPSIS normalized matrix", topsis["normalized"]),
                      ("TOPSIS weighted matrix", topsis["weighted"]),
                      ("TOPSIS ideal best and worst",
                       pd.concat([topsis["ideal_best"], topsis["ideal_worst"]], axis=1))]:
        with st.expander(title):
            st.dataframe(df, width="stretch")
    st.download_button("Download ranking (CSV)", table.to_csv(index=False), "ranking.csv")

with battle_tab:
    ui.battle(table, details, scores, w, CRIT, ahp["consistent"], max_ratio, basis, a, t,
              raw, {c["name"]: 1 if c["type"] == "Benefit" else -1 for c in criteria})

_ok = table[table.Eligible]
ui.robot(dict(ready=True, n=int(len(edited)), cr=float(ahp["CR"]), consistent=bool(ahp["consistent"]),
              winner=(str(_ok.iloc[0].Applicant) if ahp["consistent"] and not _ok.empty else None), basis=basis))

with final:
    ok = table[table.Eligible]
    if not ahp["consistent"]:
        st.error("No recommendation: fix the inconsistent AHP judgments first.")
    elif ok.empty:
        st.error(f"No applicant passes the {max_ratio:g}% rule.")
    else:
        best = ok.iloc[0]
        name = best.Applicant
        st.success(f"## Recommended: applicant {name}")
        c = st.columns(3)
        c[0].metric("AHP rank", int(best.AHP_Rank))
        c[1].metric("TOPSIS rank", int(best.TOPSIS_Rank))
        c[2].metric("Installment / income", f"{ratio[name]:.1f}%")
        st.write(f"Applicant {name} is the highest {basis}-ranked applicant who passes the {max_ratio:g}% rule.")
        tops = {"AHP": a[a.Eligible].Applicant.iloc[0], "TOPSIS": t[t.Eligible].Applicant.iloc[0]}
        if tops["AHP"] != tops["TOPSIS"]:
            st.warning(f"The methods disagree: AHP picks {tops['AHP']}, TOPSIS picks {tops['TOPSIS']}. "
                       "AHP uses 1-5 bands, while TOPSIS uses the real values.")
        st.caption("Decision support only: the manager must still verify documents and apply credit policy.")
    if not t.Eligible.all():
        st.write("Fail the repayment rule:", ", ".join(t[~t.Eligible].Applicant))
