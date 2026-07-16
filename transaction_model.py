"""
transaction_model.py
A thin QAbstractTableModel wrapper around a pandas DataFrame so it can be
displayed in a QTableView. Supports removing rows (used when transactions
are matched and should disappear from the working view).
"""

import pandas as pd
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex

DISPLAY_COLUMNS = ["date", "description", "reference", "amount"]
HEADERS = ["Date", "Description", "Reference", "Amount"]


class TransactionModel(QAbstractTableModel):
    def __init__(self, df: pd.DataFrame = None, parent=None):
        super().__init__(parent)
        self._df = df if df is not None else pd.DataFrame(columns=DISPLAY_COLUMNS + ["match_id"])

    def rowCount(self, parent=QModelIndex()):
        return len(self._df)

    def columnCount(self, parent=QModelIndex()):
        return len(DISPLAY_COLUMNS)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or role != Qt.DisplayRole:
            return None
        col_name = DISPLAY_COLUMNS[index.column()]
        value = self._df.iloc[index.row()][col_name]
        if col_name == "amount":
            try:
                return f"{float(value):,.2f}"
            except (ValueError, TypeError):
                return str(value)
        return str(value)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return HEADERS[section]
        return str(section + 1)

    def set_dataframe(self, df: pd.DataFrame):
        self.beginResetModel()
        self._df = df.reset_index(drop=True)
        self.endResetModel()

    def dataframe(self) -> pd.DataFrame:
        return self._df

    def row_at(self, row_index: int) -> dict:
        return self._df.iloc[row_index].to_dict()

    def remove_rows_by_index(self, row_indices: list):
        """Remove rows (by positional index) from the underlying DataFrame."""
        self.beginResetModel()
        keep_mask = [i not in row_indices for i in range(len(self._df))]
        self._df = self._df[keep_mask].reset_index(drop=True)
        self.endResetModel()

    def sum_of_rows(self, row_indices: list) -> float:
        if not row_indices:
            return 0.0
        return float(self._df.iloc[row_indices]["amount"].sum())
