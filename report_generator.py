"""
report_generator.py
Builds the final reconciliation report as a multi-sheet Excel file:
  - Matched Transactions: paired entries with a shared match_id, grouped together
  - Unmatched - Account A: whatever is left in account A
  - Unmatched - Account B: whatever is left in account B
  - Summary: counts and totals
"""

import pandas as pd


def generate_report(
    filepath: str,
    matched_records: list,
    unmatched_a: pd.DataFrame,
    unmatched_b: pd.DataFrame,
    account_a_name: str = "Account A",
    account_b_name: str = "Account B",
):
    """
    matched_records: list of dicts, each like:
        {
            "match_id": int,
            "a_rows": pd.DataFrame (subset from account A),
            "b_rows": pd.DataFrame (subset from account B),
        }
    """
    with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
        # ---- Matched sheet ----
        matched_rows = []
        for rec in matched_records:
            for _, row in rec["a_rows"].iterrows():
                matched_rows.append({
                    "Match ID": rec["match_id"],
                    "Account": account_a_name,
                    "Date": row["date"],
                    "Description": row["description"],
                    "Reference": row["reference"],
                    "Amount": row["amount"],
                })
            for _, row in rec["b_rows"].iterrows():
                matched_rows.append({
                    "Match ID": rec["match_id"],
                    "Account": account_b_name,
                    "Date": row["date"],
                    "Description": row["description"],
                    "Reference": row["reference"],
                    "Amount": row["amount"],
                })
        matched_df = pd.DataFrame(matched_rows)
        if matched_df.empty:
            matched_df = pd.DataFrame(columns=["Match ID", "Account", "Date", "Description", "Reference", "Amount"])
        matched_df.to_excel(writer, sheet_name="Matched Transactions", index=False)

        # ---- Unmatched sheets ----
        _prep_unmatched(unmatched_a).to_excel(writer, sheet_name=f"Unmatched - {account_a_name}"[:31], index=False)
        _prep_unmatched(unmatched_b).to_excel(writer, sheet_name=f"Unmatched - {account_b_name}"[:31], index=False)

        # ---- Summary sheet ----
        summary = pd.DataFrame({
            "Metric": [
                "Total matched pairs",
                "Total matched transactions",
                f"Unmatched remaining - {account_a_name}",
                f"Unmatched remaining - {account_b_name}",
                "Total value matched",
                f"Total value unmatched - {account_a_name}",
                f"Total value unmatched - {account_b_name}",
            ],
            "Value": [
                len(matched_records),
                len(matched_df),
                len(unmatched_a),
                len(unmatched_b),
                round(matched_df["Amount"].sum(), 2) if not matched_df.empty else 0,
                round(unmatched_a["amount"].sum(), 2) if not unmatched_a.empty else 0,
                round(unmatched_b["amount"].sum(), 2) if not unmatched_b.empty else 0,
            ],
        })
        summary.to_excel(writer, sheet_name="Summary", index=False)


def _prep_unmatched(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["Date", "Description", "Reference", "Amount"])
    out = df[["date", "description", "reference", "amount"]].copy()
    out.columns = ["Date", "Description", "Reference", "Amount"]
    return out
