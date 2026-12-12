"""Smart Loan Approval DSS - Streamlit interface. Run: streamlit run app.py"""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from ahp import run_ahp
from topsis import apply_eligibility, run_topsis
import manage
import ui

COLS = ["Applicant", "Income", "Loan_Amount", "Term_Months", "Existing_Debt_Pay"]


def installment(loan, months, rate):
    r = rate / 1200
    pay = loan / months if r == 0 else loan * r / (1 - (1 + r) ** -months)
    return float(np.round(pay / 10) * 10)


def build(d, rate, criteria, alts):
    d = d.copy()
    d["New_Installment"] = [installment(l, t, rate) for l, t in zip(d.Loan_Amount, d.Term_Months)]
    d["Repayment_Ratio"] = (d.New_Installment / d.Income * 100).round(1)
    d["Existing_Debt_Ratio"] = (d.Existing_Debt_Pay / d.Income * 100).round(1)
    raw = pd.DataFrame({"Applicant": d.Applicant})  # real values for TOPSIS
    for c in criteria:
        if c["source"] == "custom":
            values = pd.Series([a["values"][c["id"]] for a in alts], index=d.index, dtype=float)
        else:
            values = d[manage.BUILT_IN[c["source"]][2]]
        raw[c["name"]] = values
    return d, raw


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
             "AHP derives the criteria weights from your pairwise comparisons. TOPSIS then ranks the "
             "applicants on their real values by their closeness to the ideal applicant.")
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
                  consistent=bool(ahp["consistent"]), winner=None, basis="TOPSIS"))
    st.stop()

details, raw = build(edited, rate, criteria, alts)
# AHP only provides the weights. They are passed by position so user-chosen names are never re-mapped.
topsis = run_topsis(raw, w.values, [c["type"] for c in criteria], CRIT)
t = apply_eligibility(topsis["ranking"], details, max_ratio)   # TOPSIS ranking + the bank rule
ratio = details.set_index("Applicant").Repayment_Ratio

table = t[["Applicant", "Closeness", "Rank", "Eligible"]].rename(columns={"Rank": "TOPSIS_Rank"})
weights_table = pd.DataFrame({"Type": [c["type"] for c in criteria], "AHP weight": w.values}, index=CRIT)
weights_table.index.name = "Criterion"

with results:
    st.subheader("Ranking table")
    st.dataframe(table, width="stretch", hide_index=True)
    chart(t, "Applicant", "Closeness", "TOPSIS closeness (0 to 1, higher is better)", text_auto=".3f")
    for title, df in [("Criteria weights (from AHP)", weights_table),
                      ("Calculated ratios", details), ("Criteria values (TOPSIS input)", raw),
                      ("TOPSIS normalized matrix", topsis["normalized"]),
                      ("TOPSIS weighted matrix", topsis["weighted"]),
                      ("TOPSIS ideal best and worst",
                       pd.concat([topsis["ideal_best"], topsis["ideal_worst"]], axis=1))]:
        with st.expander(title):
            st.dataframe(df, width="stretch")
    st.download_button("Download ranking (CSV)", table.to_csv(index=False), "ranking.csv")

with battle_tab:
    ui.battle(table, details, CRIT, ahp["consistent"], max_ratio,
              raw, {c["name"]: 1 if c["type"] == "Benefit" else -1 for c in criteria})

_ok = table[table.Eligible]
ui.robot(dict(ready=True, n=int(len(edited)), cr=float(ahp["CR"]), consistent=bool(ahp["consistent"]),
              winner=(str(_ok.iloc[0].Applicant) if ahp["consistent"] and not _ok.empty else None), basis="TOPSIS"))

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
        c[0].metric("TOPSIS rank", int(best.TOPSIS_Rank))
        c[1].metric("TOPSIS closeness", f"{best.Closeness:.3f}")
        c[2].metric("Installment / income", f"{ratio[name]:.1f}%")
        st.write(f"Applicant {name} has the best TOPSIS rank among the applicants who pass the {max_ratio:g}% rule, "
                 "using the criteria weights derived by AHP.")
        st.caption("Decision support only: the manager must still verify documents and apply credit policy.")
    if not table.Eligible.all():
        st.write("Fail the repayment rule:", ", ".join(table[~table.Eligible].Applicant))