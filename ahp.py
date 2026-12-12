"""AHP module - Smart Loan Approval DSS.

Designed to be imported, not edited. Teammates only call these functions:

    from ahp import run_ahp_from_matrix, run_ahp, ahp_weighted_sum

Contract (what you give / what you get back)
--------------------------------------------
run_ahp_from_matrix(A, criteria=None)   A = square pairwise matrix (list / numpy / DataFrame)
run_ahp(judgments=None, criteria=None)  judgments = {(i, j): value} upper triangle; None = CIB report matrix
Both return a dict:
    "matrix"     DataFrame  pairwise matrix
    "weights"    Series     index = criteria names (same order), values sum to 1  -> feed to TOPSIS
    "lambda_max", "CI", "RI", "CR"   floats
    "consistent" bool       True when CR < 0.1

ahp_weighted_sum(scores, weights)       scores = DataFrame: Applicant + one 1-5 column per criterion
                                        returns Applicant, AHP_Score, Rank (sorted)

Nothing here reads files or prints on import. File helpers (load_*) are optional.
Criteria are NOT hard-coded in the logic: pass `criteria=[...]` to use other criteria.
"""
import argparse
from fractions import Fraction
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------
# Defaults (only used when the caller does not pass their own)
# ---------------------------------------------------------------
CRITERIA = ["Income", "Repayment_Ability", "Loan_Amount", "Existing_Debt"]

# Pairwise judgments from the CIB report (AHP Step 1), upper triangle.
# value > 1: row criterion is MORE important than column criterion.
DEFAULT_JUDGMENTS = {
    (0, 1): 2,   # Income vs Repayment Ability
    (0, 2): 2,   # Income vs Loan Amount
    (0, 3): 3,   # Income vs Existing Debt
    (1, 2): 1,   # Repayment Ability vs Loan Amount
    (1, 3): 2,   # Repayment Ability vs Existing Debt
    (2, 3): 2,   # Loan Amount vs Existing Debt
}

# Random Index (Saaty) by matrix size n
RI_TABLE = {1: 0.00, 2: 0.00, 3: 0.58, 4: 0.90, 5: 1.12, 6: 1.24,
            7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49}


def _criteria(criteria):
    return list(CRITERIA if criteria is None else criteria)


# ---------------------------------------------------------------
# Core algorithm
# ---------------------------------------------------------------
def build_pairwise_matrix(judgments=None, criteria=None):
    """Build a reciprocal matrix from upper-triangle judgments."""
    judgments = DEFAULT_JUDGMENTS if judgments is None else judgments
    n = len(_criteria(criteria))
    A = np.ones((n, n))
    for (i, j), v in judgments.items():
        if not (0 <= i < n and 0 <= j < n) or i == j:
            raise ValueError(f"Bad comparison index {(i, j)} for {n} criteria")
        A[i, j] = v
        A[j, i] = 1 / v
    return A


def validate_matrix(A, criteria=None):
    """Check a pairwise matrix (e.g. entered by a user in a form)."""
    A = np.asarray(A, dtype=float)
    n = len(_criteria(criteria))
    if A.shape != (n, n):
        raise ValueError(f"Matrix must be {n}x{n}")
    if n > max(RI_TABLE):
        raise ValueError(f"At most {max(RI_TABLE)} criteria are supported")
    if not np.allclose(np.diag(A), 1):
        raise ValueError("Diagonal must be 1")
    if not np.allclose(A * A.T, 1):
        raise ValueError("Matrix must be reciprocal: A[j][i] = 1 / A[i][j]")
    if (A < 1/9 - 1e-9).any() or (A > 9 + 1e-9).any():
        raise ValueError("Values must be between 1/9 and 9 (Saaty scale)")
    return A


def ahp_weights(A):
    """Column normalisation + row average. Returns (weights, lambda_max)."""
    norm = A / A.sum(axis=0)
    w = norm.mean(axis=1)
    lam_max = float(np.mean((A @ w) / w))
    return w, lam_max


def consistency(A, w, lam_max):
    """Returns (CI, RI, CR)."""
    n = A.shape[0]
    CI = (lam_max - n) / (n - 1) if n > 1 else 0.0
    RI = RI_TABLE[n]
    CR = CI / RI if RI > 0 else 0.0
    return CI, RI, CR


def run_ahp_from_matrix(A, criteria=None):
    """Main entry point when the user supplies the full matrix."""
    crit = _criteria(criteria)
    A = validate_matrix(A, crit)
    w, lam = ahp_weights(A)
    CI, RI, CR = consistency(A, w, lam)
    return {
        "matrix": pd.DataFrame(A, index=crit, columns=crit),
        "weights": pd.Series(w, index=crit, name="Weight"),
        "lambda_max": lam, "CI": CI, "RI": RI, "CR": CR,
        "consistent": bool(CR < 0.1),
    }


def run_ahp(judgments=None, criteria=None):
    """Main entry point when the user supplies upper-triangle judgments."""
    return run_ahp_from_matrix(build_pairwise_matrix(judgments, criteria), criteria)


def ahp_weighted_sum(scores: pd.DataFrame, weights: pd.Series):
    """Weighted sum of 1-5 scores (5 = best). Criteria are taken from weights.index."""
    missing = [c for c in weights.index if c not in scores.columns]
    if missing:
        raise ValueError(f"Scores table is missing columns: {missing}")
    out = scores[["Applicant"]].copy()
    out["AHP_Score"] = scores[list(weights.index)].values @ weights.values
    out["Rank"] = out["AHP_Score"].rank(ascending=False, method="min").astype(int)
    return out.sort_values("Rank").reset_index(drop=True)


# ---------------------------------------------------------------
# Optional file helpers (not needed when a UI passes data directly)
# ---------------------------------------------------------------
def load_judgments(path, criteria=None):
    """CSV with columns Criterion_1, Criterion_2, Value (numbers or fractions like 1/2)."""
    crit = _criteria(criteria)
    df = pd.read_csv(path, dtype=str)
    judgments = {}
    for _, row in df.iterrows():
        a, b = row["Criterion_1"].strip(), row["Criterion_2"].strip()
        if a not in crit or b not in crit or a == b:
            raise ValueError(f"Unknown or repeated criterion in row: {a}, {b}")
        i, j = crit.index(a), crit.index(b)
        v = float(Fraction(row["Value"].strip()))
        if i > j:
            i, j, v = j, i, 1 / v
        judgments[(i, j)] = v
    expected = len(crit) * (len(crit) - 1) // 2
    if len(judgments) != expected:
        raise ValueError(f"Need {expected} distinct comparisons, found {len(judgments)}")
    return judgments


def load_scores(path, criteria=None):
    """CSV with Applicant + one 1-5 column per criterion. Any number of applicants."""
    crit = _criteria(criteria)
    df = pd.read_csv(path)
    missing = [c for c in ["Applicant"] + crit if c not in df.columns]
    if missing:
        raise ValueError(f"Scores file is missing columns: {missing}")
    if df[crit].isna().any().any() or not df[crit].isin([1, 2, 3, 4, 5]).all().all():
        raise ValueError("Scores must be filled and between 1 and 5")
    return df


def save_weights(res, path):
    """Weights file to hand to TOPSIS (same criteria order)."""
    res["weights"].rename_axis("Criterion").reset_index().to_csv(path, index=False)


# ---------------------------------------------------------------
# Command-line test run: python ahp.py [--judgments f.csv] [--scores f.csv]
# ---------------------------------------------------------------
if __name__ == "__main__":
    here = Path(__file__).parent
    p = argparse.ArgumentParser(description="AHP for the Smart Loan DSS")
    p.add_argument("--judgments", default=here / "ahp_judgments.csv")
    p.add_argument("--scores", default=here / "ahp_input_scores.csv")
    args = p.parse_args()

    res = run_ahp(load_judgments(args.judgments))
    pd.set_option("display.precision", 4)
    print("Pairwise matrix:\n", res["matrix"], "\n")
    print("Weights:\n", res["weights"], "\n")
    print(f"lambda_max = {res['lambda_max']:.4f}")
    print(f"CI = {res['CI']:.4f} | RI = {res['RI']} | CR = {res['CR']:.4f}")
    if res["consistent"]:
        print("Consistent (CR < 0.1)? True\n")
    else:
        print("WARNING: CR >= 0.1, the judgments are inconsistent. Revise the comparisons.\n")

    ranking = ahp_weighted_sum(load_scores(args.scores), res["weights"])
    print(ranking.to_string(index=False))
    save_weights(res, here / "ahp_weights.csv")
    ranking.to_csv(here / "ahp_ranking.csv", index=False)
    print("\nSaved: ahp_weights.csv, ahp_ranking.csv")
