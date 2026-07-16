"""
file_loader.py
Handles reading raw CSV/Excel bank statement files into pandas DataFrames.
No assumptions about column names are made here - that's handled by the
mapping dialog. This module only worries about getting raw tabular data
off disk into memory.
"""

import os
import pandas as pd


SUPPORTED_EXTENSIONS = (".csv", ".xlsx", ".xls")


def load_raw_file(filepath: str) -> pd.DataFrame:
    """
    Load a CSV or Excel file into a raw DataFrame (all columns as strings
    where possible, header row assumed to be the first row).

    Raises ValueError for unsupported file types, and passes through
    pandas exceptions (e.g. corrupt file) so the caller can show a
    friendly error dialog.
    """
    ext = os.path.splitext(filepath)[1].lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext}'. Please provide a .csv, .xlsx, or .xls file."
        )

    if ext == ".csv":
        # Try a couple of common encodings used by Indian bank export tools
        for encoding in ("utf-8-sig", "utf-8", "latin1"):
            try:
                df = pd.read_csv(filepath, encoding=encoding, dtype=str)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ValueError("Could not decode CSV file with common encodings.")
    else:
        df = pd.read_excel(filepath, dtype=str)

    # Drop fully empty rows/columns which are common in bank statement exports
    df = df.dropna(how="all")
    df = df.dropna(axis=1, how="all")
    df = df.reset_index(drop=True)

    # Strip whitespace from header names
    df.columns = [str(c).strip() for c in df.columns]

    return df


def get_column_names(df: pd.DataFrame) -> list:
    return list(df.columns)
