"""TOPSIS module - Smart Loan Approval DSS (Task 4).

Designed to be imported, not edited. The Streamlit team only calls:

    from ahp import run_ahp_from_matrix
    from topsis import run_topsis

    ahp = run_ahp_from_matrix(matrix)                  # AHP gives the weights
    res = run_topsis(decision_matrix, ahp["weights"])  # TOPSIS ranks with them

Contract (what you give / what you get back)
--------------------------------------------
run_topsis(matrix, weights, types=None, criteria=None)

    matrix    DataFrame: column "Applicant" + one column per criterion holding the
              REAL values (EGP and %), NOT the 1-5 scores. This is
              topsis_input_raw.csv. Any number (>= 2) of applicants.
    weights   AHP weights: pandas Series (names or order), list or numpy array.
              Same order as the criteria. They are re-scaled to sum to 1.
    types     list of "Benefit" / "Cost", same order as the criteria.
              None = the project defaults (Income Benefit, the other three Cost).
    criteria  list of criterion column names. None = the project defaults.

Returns a dict:
    "normalized"   DataFrame  normalised decision matrix R      (Step 1)
    "weighted"     DataFrame  weighted normalised matrix V      (Step 2)
    "ideal_best"   Series     A+  (max for Benefit, min for Cost)   (Step 3)
    "ideal_worst"  Series     A-  (min for Benefit, max for Cost)   (Step 3)
    "ranking"      DataFrame  Applicant, S_plus, S_minus, Closeness, Rank
                              (sorted, Rank 1 = best)           (Steps 4-6)
    "weights"      Series     the weights actually used (sum = 1)
    "types"        Series     Benefit / Cost per criterion

Cost criteria are handled HERE (through A+ / A-). Never feed TOPSIS the 1-5
scores of ahp_input_scores.csv, or the Cost criteria would be reversed twice.

Nothing here reads files or prints on import. File helpers (load_*) are optional.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------
# Defaults (same four criteria, same order as the whole project)
# ---------------------------------------------------------------
CRITERIA = ["Income", "Repayment_Ratio", "Loan_Amount", "Existing_Debt_Ratio"]
TYPES = ["Benefit", "Cost", "Cost", "Cost"]

# AHP names the criteria "Repayment_Ability" / "Existing_Debt"; the raw data
# uses the ratio names. Same criteria, same position - this maps one to the other.
AHP_ALIASES = {"Repayment_Ability": "Repayment_Ratio",
               "Existing_Debt": "Existing_Debt_Ratio"}

MAX_REPAYMENT_RATIO = 40.0   # bank rule: installment must not exceed 40% of income


# ---------------------------------------------------------------
# Input checks
# ---------------------------------------------------------------
def _clean_types(types, n):
    if types is None:
        if n != len(TYPES):
            raise ValueError("Pass `types` when you use your own criteria")
        types = TYPES
    types = [str(t).strip().capitalize() for t in types]
    if len(types) != n:
        raise ValueError(f"Need {n} criteria types, got {len(types)}")
    bad = [t for t in types if t not in ("Benefit", "Cost")]
    if bad:
        raise ValueError(f"Criteria types must be 'Benefit' or 'Cost', got {bad}")
    return types


def _clean_weights(weights, criteria):
    """Return weights as a Series in the criteria order, scaled to sum to 1."""
    if isinstance(weights, pd.Series):
        w = weights.copy()
        w.index = [AHP_ALIASES.get(str(k), str(k)) for k in w.index]
        if set(w.index) != set(criteria) or len(w) != len(criteria):
            raise ValueError(
                f"Weight names {list(weights.index)} do not match criteria {criteria}")
        w = w.loc[criteria]                      # same order as the criteria
    elif isinstance(weights, dict):
        return _clean_weights(pd.Series(weights), criteria)
    else:                                         # list / numpy array: by position
        w = pd.Series(np.asarray(weights, dtype=float).ravel(), dtype=float)
        if len(w) != len(criteria):
            raise ValueError(f"Need {len(criteria)} weights, got {len(w)}")
        w.index = criteria
    w = w.astype(float)
    if w.isna().any() or (w < 0).any() or not np.isfinite(w).all():
        raise ValueError("Weights must be finite and not negative")
    if w.sum() <= 0:
        raise ValueError("The weights sum to zero")
    w = w / w.sum()   # a uniform re-scaling never changes the TOPSIS ranking
    w.name = "Weight"
    return w


def _clean_matrix(matrix, criteria):
    missing = [c for c in ["Applicant"] + criteria if c not in matrix.columns]
    if missing:
        raise ValueError(f"Decision matrix is missing columns: {missing}")
    df = matrix[["Applicant"] + criteria].copy()
    if len(df) < 2:
        raise ValueError("TOPSIS needs at least 2 applicants")
    if df["Applicant"].duplicated().any():
        raise ValueError("Applicant names must be unique")
    vals = df[criteria].apply(pd.to_numeric, errors="coerce")
    if vals.isna().any().any():
        raise ValueError("The decision matrix has empty or non-numeric values")
    if not np.isfinite(vals.values).all() or (vals.values < 0).any():
        raise ValueError("Decision matrix values must be finite and not negative")
    df[criteria] = vals.astype(float)
    return df.reset_index(drop=True)


# ---------------------------------------------------------------
# The six TOPSIS steps
# ---------------------------------------------------------------
def normalize_matrix(X):
    """Step 1 - vector normalisation: r_ij = x_ij / sqrt(sum_i x_ij^2)."""
    X = np.asarray(X, dtype=float)
    norm = np.sqrt((X ** 2).sum(axis=0))
    norm[norm == 0] = 1.0           # an all-zero column stays zero (no division by 0)
    return X / norm


def weighted_matrix(R, w):
    """Step 2 - v_ij = w_j * r_ij."""
    return np.asarray(R, dtype=float) * np.asarray(w, dtype=float)


def ideal_solutions(V, types):
    """Step 3 - A+ (best) and A- (worst) of every column, using Benefit/Cost."""
    V = np.asarray(V, dtype=float)
    is_benefit = np.array([t == "Benefit" for t in types])
    best = np.where(is_benefit, V.max(axis=0), V.min(axis=0))
    worst = np.where(is_benefit, V.min(axis=0), V.max(axis=0))
    return best, worst


def distances(V, best, worst):
    """Step 4 - Euclidean distance of every applicant to A+ and to A-."""
    V = np.asarray(V, dtype=float)
    s_plus = np.sqrt(((V - best) ** 2).sum(axis=1))
    s_minus = np.sqrt(((V - worst) ** 2).sum(axis=1))
    return s_plus, s_minus


def closeness_coefficient(s_plus, s_minus):
    """Step 5 - C_i = S-_i / (S+_i + S-_i), between 0 (worst) and 1 (best)."""
    total = s_plus + s_minus
    out = np.zeros_like(total, dtype=float)
    np.divide(s_minus, total, out=out, where=total > 0)
    return out


def rank_scores(closeness):
    """Step 6 - rank 1 = highest closeness. Equal values share a rank."""
    return pd.Series(np.round(closeness, 12)).rank(ascending=False, method="min").astype(int).values


def run_topsis(matrix, weights, types=None, criteria=None):
    """Main entry point. See the module docstring for the contract."""
    crit = list(CRITERIA if criteria is None else criteria)
    types = _clean_types(types, len(crit))
    w = _clean_weights(weights, crit)
    df = _clean_matrix(matrix, crit)
    names = df["Applicant"].astype(str).values

    X = df[crit].values
    R = normalize_matrix(X)
    V = weighted_matrix(R, w.values)
    best, worst = ideal_solutions(V, types)
    s_plus, s_minus = distances(V, best, worst)
    C = closeness_coefficient(s_plus, s_minus)

    ranking = pd.DataFrame({"Applicant": names, "S_plus": s_plus, "S_minus": s_minus,
                            "Closeness": C, "Rank": rank_scores(C)})
    ranking = ranking.sort_values(["Rank", "Applicant"]).reset_index(drop=True)

    idx = pd.Index(names, name="Applicant")
    return {
        "normalized": pd.DataFrame(R, index=idx, columns=crit),
        "weighted": pd.DataFrame(V, index=idx, columns=crit),
        "ideal_best": pd.Series(best, index=crit, name="Ideal_Best (A+)"),
        "ideal_worst": pd.Series(worst, index=crit, name="Ideal_Worst (A-)"),
        "ranking": ranking,
        "weights": w,
        "types": pd.Series(types, index=crit, name="Type"),
    }


# ---------------------------------------------------------------
# Bank eligibility rule (installment <= 40% of income)
# ---------------------------------------------------------------
def apply_eligibility(ranking, matrix, max_ratio=MAX_REPAYMENT_RATIO):
    """Add an Eligible column (Repayment_Ratio <= max_ratio) to the ranking.

    The TOPSIS ranking itself is not changed. "Recommended" marks the best-ranked
    applicant who also passes the bank rule, so a high-scoring applicant that
    breaks the 40% rule is never recommended.
    """
    ratio = matrix.set_index("Applicant")["Repayment_Ratio"]
    out = ranking.copy()
    out["Eligible"] = out["Applicant"].map(lambda a: bool(ratio[a] <= max_ratio))
    out["Recommended"] = False
    ok = out[out["Eligible"]]
    if not ok.empty:
        out.loc[ok.index[0], "Recommended"] = True    # ranking is sorted best first
    return out


# ---------------------------------------------------------------
# Sensitivity analysis helper (used in Task 6)
# ---------------------------------------------------------------
def weight_sensitivity(matrix, weights, criterion, new_weights, types=None, criteria=None):
    """Re-run TOPSIS while changing the weight of ONE criterion.

    For every value in `new_weights` (0 to 1) the chosen criterion gets that weight
    and the other weights are scaled so the total stays 1. Returns a table with one
    row per applicant and one column per tested weight (the Rank), plus Closeness.
    """
    crit = list(CRITERIA if criteria is None else criteria)
    base = _clean_weights(weights, crit)
    if criterion not in crit:
        raise ValueError(f"Unknown criterion: {criterion}")
    others = base.drop(criterion)
    ranks, scores = {}, {}
    for nw in new_weights:
        if not 0 <= nw <= 1:
            raise ValueError("Tested weights must be between 0 and 1")
        w = others / others.sum() * (1 - nw)
        w[criterion] = nw
        r = run_topsis(matrix, w.loc[crit], types, crit)["ranking"].set_index("Applicant")
        label = f"{nw:.2f}"
        ranks[label], scores[label] = r["Rank"], r["Closeness"]
    return pd.DataFrame(ranks), pd.DataFrame(scores)


# ---------------------------------------------------------------
# Optional file helpers (not needed when a UI passes data directly)
# ---------------------------------------------------------------
def load_decision_matrix(path):
    """topsis_input_raw.csv: Applicant + one real-value column per criterion."""
    return pd.read_csv(path)


def load_criteria_types(path, criteria=None):
    """criteria_types.csv -> list of types in the order of `criteria`."""
    crit = list(CRITERIA if criteria is None else criteria)
    df = pd.read_csv(path).set_index("Criterion")
    missing = [c for c in crit if c not in df.index]
    if missing:
        raise ValueError(f"criteria_types file is missing: {missing}")
    return df.loc[crit, "Type"].tolist()


def load_weights(path):
    """ahp_weights.csv (written by ahp.py) -> Series."""
    df = pd.read_csv(path)
    return pd.Series(df["Weight"].values, index=df["Criterion"].values, name="Weight")


def save_results(res, folder):
    """Write the TOPSIS outputs as CSV files."""
    folder = Path(folder)
    res["normalized"].to_csv(folder / "topsis_normalized_matrix.csv")
    res["weighted"].to_csv(folder / "topsis_weighted_matrix.csv")
    pd.DataFrame({"Ideal_Best": res["ideal_best"], "Ideal_Worst": res["ideal_worst"],
                  "Type": res["types"]}).rename_axis("Criterion").to_csv(
        folder / "topsis_ideal_solutions.csv")
    res["ranking"].to_csv(folder / "topsis_ranking.csv", index=False)


# ---------------------------------------------------------------
# Command-line test run: python topsis.py [--matrix f.csv] [--types f.csv] [--weights f.csv]
# ---------------------------------------------------------------
if __name__ == "__main__":
    here = Path(__file__).parent
    p = argparse.ArgumentParser(description="TOPSIS for the Smart Loan DSS")
    p.add_argument("--matrix", default=here / "topsis_input_raw.csv")
    p.add_argument("--types", default=here / "criteria_types.csv")
    p.add_argument("--weights", default=here / "ahp_weights.csv")
    args = p.parse_args()

    matrix = load_decision_matrix(args.matrix)
    types = load_criteria_types(args.types)
    res = run_topsis(matrix, load_weights(args.weights), types)

    pd.set_option("display.precision", 4)
    pd.set_option("display.width", 150)
    print("Decision matrix (real values):\n", matrix.to_string(index=False), "\n")
    print("Criteria weights (from AHP) and types:\n",
          pd.DataFrame({"Weight": res["weights"], "Type": res["types"]}), "\n")
    print("Step 1 - Normalized matrix R:\n", res["normalized"], "\n")
    print("Step 2 - Weighted normalized matrix V:\n", res["weighted"], "\n")
    print("Step 3 - Ideal solutions:\n",
          pd.DataFrame({"Ideal_Best (A+)": res["ideal_best"],
                        "Ideal_Worst (A-)": res["ideal_worst"]}), "\n")
    final = apply_eligibility(res["ranking"], matrix)
    print("Steps 4-6 - Distances, closeness coefficient and rank:\n",
          final.to_string(index=False), "\n")
    best = final[final["Recommended"]]
    if best.empty:
        print("No applicant passes the 40% rule.")
    else:
        print(f"Recommended applicant: {best.iloc[0]['Applicant']} "
              f"(closeness = {best.iloc[0]['Closeness']:.4f})")
    save_results(res, here)
    print("\nSaved: topsis_normalized_matrix.csv, topsis_weighted_matrix.csv, "
          "topsis_ideal_solutions.csv, topsis_ranking.csv")
