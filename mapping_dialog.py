"""
mapping_dialog.py
A dialog that lets the user map arbitrary statement columns onto the
standardized internal schema:

    date, description, reference, amount

Supports two amount styles:
  1. Single "Amount" column + a sign convention (values already signed,
     or a separate Dr/Cr indicator column)
  2. Separate Debit column and Credit column (most common bank export
     format) -> internal amount = credit_value - debit_value
"""

import pandas as pd
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QComboBox, QDialogButtonBox, QLabel,
    QVBoxLayout, QRadioButton, QButtonGroup, QWidget, QHBoxLayout
)


NONE_OPTION = "-- none --"


class MappingDialog(QDialog):
    """
    Returns a standardized DataFrame via .get_result() after exec(),
    with columns: date, description, reference, amount
    Amount sign convention: positive = credit (money in), negative = debit (money out).
    """

    def __init__(self, account_label: str, raw_df: pd.DataFrame, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Map Columns - {account_label}")
        self.raw_df = raw_df
        self.result_df = None

        columns = [NONE_OPTION] + list(raw_df.columns)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"<b>{account_label}</b> - {len(raw_df)} rows detected. "
                                 f"Map the statement columns below:"))

        form = QFormLayout()

        self.date_cb = QComboBox(); self.date_cb.addItems(columns)
        self.desc_cb = QComboBox(); self.desc_cb.addItems(columns)
        self.ref_cb = QComboBox(); self.ref_cb.addItems(columns)

        form.addRow("Date column:", self.date_cb)
        form.addRow("Description column:", self.desc_cb)
        form.addRow("Reference / Cheque No. (optional):", self.ref_cb)

        layout.addLayout(form)

        # Amount mode selector
        mode_widget = QWidget()
        mode_layout = QHBoxLayout(mode_widget)
        self.single_radio = QRadioButton("Single Amount column")
        self.split_radio = QRadioButton("Separate Debit / Credit columns")
        self.split_radio.setChecked(True)
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.single_radio)
        self.mode_group.addButton(self.split_radio)
        mode_layout.addWidget(self.single_radio)
        mode_layout.addWidget(self.split_radio)
        layout.addWidget(QLabel("Amount format:"))
        layout.addWidget(mode_widget)

        self.amount_form = QFormLayout()
        self.amount_cb = QComboBox(); self.amount_cb.addItems(columns)
        self.debit_cb = QComboBox(); self.debit_cb.addItems(columns)
        self.credit_cb = QComboBox(); self.credit_cb.addItems(columns)

        self.amount_form.addRow("Amount column (signed, credit positive):", self.amount_cb)
        self.amount_form.addRow("Debit column:", self.debit_cb)
        self.amount_form.addRow("Credit column:", self.credit_cb)
        layout.addLayout(self.amount_form)

        self._auto_select_defaults(columns)
        self._update_amount_fields_enabled()

        self.single_radio.toggled.connect(self._update_amount_fields_enabled)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: red;")
        layout.addWidget(self.error_label)

    def _auto_select_defaults(self, columns):
        """Best-effort auto-detection based on common header names."""
        lower_map = {c.lower(): c for c in columns if c != NONE_OPTION}

        def try_set(combo, keywords):
            for kw in keywords:
                for lc, original in lower_map.items():
                    if kw in lc:
                        combo.setCurrentText(original)
                        return

        try_set(self.date_cb, ["date"])
        try_set(self.desc_cb, ["narration", "description", "particular", "remark"])
        try_set(self.ref_cb, ["ref", "cheque", "chq"])
        try_set(self.debit_cb, ["debit", "withdrawal", "dr"])
        try_set(self.credit_cb, ["credit", "deposit", "cr"])
        try_set(self.amount_cb, ["amount"])

    def _update_amount_fields_enabled(self):
        single = self.single_radio.isChecked()
        self.amount_cb.setEnabled(single)
        self.debit_cb.setEnabled(not single)
        self.credit_cb.setEnabled(not single)

    def _on_accept(self):
        try:
            self.result_df = self._build_standard_df()
            self.accept()
        except Exception as e:
            self.error_label.setText(f"Error: {e}")

    def _build_standard_df(self) -> pd.DataFrame:
        df = self.raw_df.copy()

        date_col = self.date_cb.currentText()
        desc_col = self.desc_cb.currentText()
        ref_col = self.ref_cb.currentText()

        if date_col == NONE_OPTION or desc_col == NONE_OPTION:
            raise ValueError("Date and Description columns are required.")

        out = pd.DataFrame()
        out["date"] = df[date_col]
        out["description"] = df[desc_col]
        out["reference"] = df[ref_col] if ref_col != NONE_OPTION else ""

        if self.single_radio.isChecked():
            amount_col = self.amount_cb.currentText()
            if amount_col == NONE_OPTION:
                raise ValueError("Please select an Amount column.")
            out["amount"] = self._to_numeric(df[amount_col])
        else:
            debit_col = self.debit_cb.currentText()
            credit_col = self.credit_cb.currentText()
            if debit_col == NONE_OPTION and credit_col == NONE_OPTION:
                raise ValueError("Please select at least a Debit or Credit column.")

            debit_vals = self._to_numeric(df[debit_col]) if debit_col != NONE_OPTION else 0
            credit_vals = self._to_numeric(df[credit_col]) if credit_col != NONE_OPTION else 0
            out["amount"] = credit_vals - debit_vals

        # Try to parse dates; fall back to raw string if parsing fails
        parsed_dates = pd.to_datetime(out["date"], errors="coerce", dayfirst=True)
        out["date"] = parsed_dates.dt.strftime("%Y-%m-%d").fillna(out["date"].astype(str))

        out = out.dropna(subset=["amount"]).reset_index(drop=True)
        out["match_id"] = ""  # populated once matched
        return out

    @staticmethod
    def _to_numeric(series: pd.Series) -> pd.Series:
        cleaned = (
            series.astype(str)
            .str.replace(",", "", regex=False)
            .str.replace("₹", "", regex=False)
            .str.strip()
            .replace({"": "0", "nan": "0", "-": "0"})
        )
        return pd.to_numeric(cleaned, errors="coerce").fillna(0)

    def get_result(self) -> pd.DataFrame:
        return self.result_df
