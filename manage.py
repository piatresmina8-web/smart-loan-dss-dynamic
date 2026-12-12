"""Dynamic criteria and alternatives: session state, validation and editing controls.

st.session_state holds the single source of truth:
    crit      [{id, name, source, type, limits}]
    alts      [{id, name, income, loan, term, debt, values: {criterion id: number}}]
    judg      {(criterion id, criterion id): "1/3" ... "9"}
Widgets are keyed by these ids (never by position or name), so adding, removing
or renaming an item cannot shift another item's data.
"""
import json
from fractions import Fraction
from itertools import combinations
from pathlib import Path

import pandas as pd
import streamlit as st

from ahp import CRITERIA, DEFAULT_JUDGMENTS, RI_TABLE

MIN_CRITERIA, MAX_CRITERIA = 2, max(RI_TABLE)  # AHP's Random Index table ends here
SCALE = [f"1/{k}" for k in range(9, 1, -1)] + [str(k) for k in range(1, 10)]
RESERVED = {"applicant"}  # column name used by ahp.py / topsis.py
NEW_APPLICATION = dict(income=20000, loan=100000, term=60, debt=0)
DEFAULT_LIMITS = [20.0, 40.0, 60.0, 80.0]

# Criteria the app can calculate from the loan application itself.
# key: (default name, type, application column, description)
BUILT_IN = {
    "income": (CRITERIA[0], "Benefit", "Income", "Higher monthly income makes an applicant stronger."),
    "repayment": (CRITERIA[1], "Cost", "Repayment_Ratio", "New installment as a share of income. Lower is safer."),
    "loan": (CRITERIA[2], "Cost", "Loan_Amount", "Smaller requests carry less risk for the bank."),
    "debt": (CRITERIA[3], "Cost", "Existing_Debt_Ratio", "Current debt payments as a share of income."),
}


def _new_id():
    st.session_state.next_id = st.session_state.get("next_id", 0) + 1
    return st.session_state.next_id


def _flash(message, ok=True):
    st.session_state.setdefault("flash", []).append((message, "✅" if ok else "⚠️"))


def show_messages():
    for message, icon in st.session_state.pop("flash", []):
        st.toast(message, icon=icon)


# ------------------------------------------------------------------ state
def load_sample():
    """Replaces the alternatives with the sample applications."""
    df = pd.read_csv(Path(__file__).parent / "applicants_inputs.csv")
    st.session_state.alts = [
        dict(id=_new_id(), name=str(r.Applicant), income=int(r.Income), loan=int(r.Loan_Amount),
             term=int(r.Term_Months), debt=int(r.Existing_Debt_Pay),
             values={c["id"]: None for c in st.session_state.crit if c["source"] == "custom"})
        for r in df.itertuples()]


def reset():
    """Starts a new analysis: default criteria, default judgments, sample applications."""
    st.session_state.crit = [dict(id=_new_id(), name=v[0], source=k, type=v[1], limits=None)
                             for k, v in BUILT_IN.items()]
    ids = [c["id"] for c in st.session_state.crit]
    st.session_state.judg = {(ids[i], ids[j]): str(v) for (i, j), v in DEFAULT_JUDGMENTS.items()}
    load_sample()
    st.session_state.calculated = None


def init():
    if "crit" not in st.session_state:
        reset()


def signature(*settings):
    """Changes whenever any input that affects the results changes."""
    s = st.session_state
    judg = [s.judg.get((a["id"], b["id"]), "1") for a, b in combinations(s.crit, 2)]
    return json.dumps([s.crit, s.alts, judg, settings])


def names():
    return [c["name"] for c in st.session_state.crit]


def judgments():
    """Upper-triangle judgments by position, the format run_ahp() expects."""
    s = st.session_state
    return {(i, j): float(Fraction(s.judg.get((s.crit[i]["id"], s.crit[j]["id"]), "1")))
            for i, j in combinations(range(len(s.crit)), 2)}


def custom_errors():
    errors = []
    for c in st.session_state.crit:
        if c["source"] != "custom":
            continue
        if any(a["values"].get(c["id"]) is None for a in st.session_state.alts):
            errors.append(f"Enter a value for '{c['name']}' for every applicant (Loan Applications tab).")
        limits = c["limits"]
        if any(x is None for x in limits) or any(x >= y for x, y in zip(limits, limits[1:])):
            errors.append(f"The score limits of '{c['name']}' must be filled and increasing (Criteria Weights tab).")
    return errors


# ------------------------------------------------------------------ widgets
def _field(widget, label, key, value, save, **kw):
    """A widget seeded from the state, writing back to it on change."""
    if key not in st.session_state:
        st.session_state[key] = value
    if widget is st.number_input:
        kw["value"] = None  # the value comes from session_state; None allows empty fields
    widget(label, key=key, on_change=lambda: save(st.session_state[key]), **kw)


def _name_problem(name, items, own_id=None):
    if not name:
        return "The name cannot be empty."
    if name.casefold() in RESERVED:
        return f"'{name}' is reserved. Choose another name."
    if any(i["name"].casefold() == name.casefold() and i["id"] != own_id for i in items):
        return f"'{name}' is already used. Names must be unique."
    return None


def _rename(item, items, key):
    new = st.session_state[key].strip()
    problem = _name_problem(new, items, item["id"])
    if problem:
        _flash(problem, ok=False)
    elif new != item["name"]:
        _flash(f"Renamed to '{new}'.")
        item["name"] = new
    st.session_state[key] = item["name"]


def _name_field(item, items, key, label):
    if key not in st.session_state:
        st.session_state[key] = item["name"]
    st.text_input(label, key=key, max_chars=40, on_change=_rename, args=(item, items, key))


# ------------------------------------------------------------------ confirmation
@st.dialog("Please confirm")
def _confirm(message, action):
    st.write(message)
    yes, no = st.columns(2)
    if yes.button("Yes, continue", type="primary", width="stretch"):
        action()
        st.rerun()
    if no.button("Cancel", width="stretch"):
        st.rerun()


def _delete_criterion(cid):
    s = st.session_state
    s.crit = [c for c in s.crit if c["id"] != cid]
    s.judg = {k: v for k, v in s.judg.items() if cid not in k}
    for a in s.alts:
        a["values"].pop(cid, None)
    _flash("Criterion removed.")


def _delete_alternative(aid):
    st.session_state.alts = [a for a in st.session_state.alts if a["id"] != aid]
    _flash("Alternative removed.")


def reset_button():
    if st.button("🔄 Reset (new analysis)", width="stretch"):
        def action():
            reset()
            _flash("Started a new analysis.")
        _confirm("All your criteria, comparisons and applications will be replaced by the defaults.", action)


# ------------------------------------------------------------------ criteria
def _add_criterion():
    s = st.session_state
    source = s.new_crit_source
    default = BUILT_IN[source][0] if source != "custom" else ""
    name = s.new_crit_name.strip() or default
    problem = _name_problem(name, s.crit)
    if len(s.crit) >= MAX_CRITERIA:
        problem = f"AHP supports at most {MAX_CRITERIA} criteria."
    if problem:
        _flash(problem, ok=False)
        return
    cid = _new_id()
    s.crit.append(dict(id=cid, name=name, source=source,
                       type=BUILT_IN[source][1] if source != "custom" else s.new_crit_type,
                       limits=None if source != "custom" else list(DEFAULT_LIMITS)))
    if source == "custom":
        for a in s.alts:
            a["values"][cid] = None
        _flash(f"'{name}' added. Now enter its values, score limits and comparisons.")
    else:
        _flash(f"'{name}' added. Now set its comparisons.")


def criteria_manager():
    s = st.session_state
    st.subheader("1. Criteria")
    st.caption(f"Rename, add or remove criteria ({MIN_CRITERIA} to {MAX_CRITERIA}).")
    for c in s.crit:
        cid = c["id"]
        with st.container(border=True, key=f"crit_{cid}"):
            left, mid, right = st.columns([5, 4, 1], vertical_alignment="bottom")
            with left:
                _name_field(c, s.crit, f"cname_{cid}", "Criterion name")
            if c["source"] == "custom":
                _field(mid.radio, "Type", f"ctype_{cid}", c["type"], lambda v, c=c: c.update(type=v),
                       options=["Benefit", "Cost"], horizontal=True,
                       help="Benefit: higher is better. Cost: lower is better.")
            else:
                mid.caption(f"{c['type']} · calculated from {BUILT_IN[c['source']][2].replace('_', ' ')}")
            if right.button("🗑️", key=f"cdel_{cid}", help="Remove this criterion",
                            disabled=len(s.crit) <= MIN_CRITERIA):
                _confirm(f"Remove **{c['name']}** with its comparisons and entered values?",
                         lambda cid=cid: _delete_criterion(cid))
            if c["source"] == "custom":
                st.caption("Score limits: they turn this value into the 1-5 score that AHP uses. "
                           + ("Reaching each higher limit adds a point." if c["type"] == "Benefit"
                              else "Exceeding each higher limit removes a point."))
                for k, col in enumerate(st.columns(4)):
                    with col:
                        _field(st.number_input, f"Limit {k + 1}", f"lim_{cid}_{k}", c["limits"][k],
                               lambda v, c=c, k=k: c["limits"].__setitem__(k, v), min_value=0.0, step=1.0)

    used = {c["source"] for c in s.crit}
    sources = ["custom"] + [k for k in BUILT_IN if k not in used]
    if s.get("new_crit_source") not in sources:
        s.pop("new_crit_source", None)
    with st.form("add_criterion", clear_on_submit=True):
        a, b, c = st.columns(3)
        a.text_input("New criterion name", key="new_crit_name", max_chars=40)
        b.selectbox("Values come from", sources, key="new_crit_source",
                    format_func=lambda k: "My own numbers" if k == "custom" else BUILT_IN[k][0],
                    help="Removed built-in criteria can be added back here.")
        c.radio("Type (own numbers only)", ["Benefit", "Cost"], key="new_crit_type", horizontal=True)
        st.form_submit_button("➕ Add Criterion", on_click=_add_criterion,
                              disabled=len(s.crit) >= MAX_CRITERIA)


def comparisons():
    s = st.session_state
    st.subheader("2. Pairwise comparisons")
    st.caption("A value above 1 favours the first criterion; a fraction favours the second.")
    columns = st.columns(2)
    for k, (a, b) in enumerate(combinations(s.crit, 2)):
        pair = (a["id"], b["id"])
        with columns[k % 2].container(border=True, key=f"wcard_{pair[0]}_{pair[1]}"):
            _field(st.select_slider, f"{a['name']} vs {b['name']}", f"j_{pair[0]}_{pair[1]}",
                   s.judg.get(pair, "1"), lambda v, pair=pair: s.judg.__setitem__(pair, v), options=SCALE)


# ------------------------------------------------------------------ alternatives
def _add_alternative():
    s = st.session_state
    name = s.new_alt_name.strip()
    problem = _name_problem(name, s.alts)
    if problem:
        _flash(problem, ok=False)
        return
    s.alts.append(dict(id=_new_id(), name=name, **NEW_APPLICATION,
                       values={c["id"]: None for c in s.crit if c["source"] == "custom"}))
    _flash(f"'{name}' added. Check its figures.")


def alternatives_manager():
    s = st.session_state
    st.subheader("Alternatives (applicants)")
    st.caption("Edit any field. Amounts are in EGP.")
    custom = [c for c in s.crit if c["source"] == "custom"]
    fields = [("income", "Monthly income", 1, None, 1000), ("loan", "Loan amount", 1, None, 5000),
              ("term", "Term (months)", 1, 120, 1)]
    if any(c["source"] == "debt" for c in s.crit):  # only that criterion uses the debt
        fields.append(("debt", "Existing monthly debt", 0, None, 500))
    for alt in s.alts:
        aid = alt["id"]
        with st.container(border=True, key=f"alt_{aid}"):
            left, right = st.columns([9, 1], vertical_alignment="bottom")
            with left:
                _name_field(alt, s.alts, f"aname_{aid}", "Applicant name")
            if right.button("🗑️", key=f"adel_{aid}", help="Remove this applicant"):
                _confirm(f"Remove **{alt['name']}** and all of its data?",
                         lambda aid=aid: _delete_alternative(aid))
            for col, (f, label, low, high, step) in zip(st.columns(len(fields)), fields):
                with col:
                    _field(st.number_input, label, f"a{aid}_{f}", alt[f],
                           lambda v, alt=alt, f=f: alt.update({f: v}),
                           min_value=low, max_value=high, step=step)
            if custom:
                cols = st.columns(4)
                for k, c in enumerate(custom):
                    with cols[k % 4]:
                        _field(st.number_input, c["name"], f"a{aid}_c{c['id']}", alt["values"].get(c["id"]),
                               lambda v, alt=alt, cid=c["id"]: alt["values"].__setitem__(cid, v),
                               min_value=0.0, step=1.0, placeholder="Required")

    with st.form("add_alternative", clear_on_submit=True):
        st.text_input("New applicant name", key="new_alt_name", max_chars=40)
        st.form_submit_button("➕ Add Alternative", on_click=_add_alternative)

    if st.button("Restore sample data"):
        def action():
            load_sample()
            _flash("Sample applications restored.")
        _confirm("Your applications will be replaced by the sample data.", action)