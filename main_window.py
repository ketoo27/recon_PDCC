"""
main_window.py
Main application window for the DCC Bank Reconciliation MVP.

Workflow:
  1. Load Account A and Account B statement files (CSV/Excel)
  2. Map columns for each via MappingDialog
  3. View both accounts side-by-side in two tables
  4. Select rows from each side whose combined amount sums to zero
  5. Click "Match Selected" -> rows disappear from the working view,
     recorded internally as a matched pair
  6. Click "Export Report" -> generates an Excel file with matched and
     remaining unmatched transactions

Everything lives in memory for the duration of the run (pandas
DataFrames + a Python list for matched records). Nothing is written to
disk until the user explicitly exports the report.
"""

import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTableView, QLabel, QFileDialog, QMessageBox,
    QAbstractItemView, QGroupBox, QSplitter
)
from PySide6.QtCore import Qt

from file_loader import load_raw_file
from mapping_dialog import MappingDialog
from transaction_model import TransactionModel
from report_generator import generate_report

ROUNDING_TOLERANCE = 0.01  # paise-level float tolerance


class AccountPanel(QGroupBox):
    """One side of the reconciliation screen (either Account A or B)."""

    def __init__(self, title: str, parent=None):
        super().__init__(title, parent)
        self.model = TransactionModel()

        layout = QVBoxLayout(self)

        btn_row = QHBoxLayout()
        self.load_btn = QPushButton(f"Load {title} File...")
        self.filename_label = QLabel("No file loaded")
        self.filename_label.setStyleSheet("color: gray; font-style: italic;")
        btn_row.addWidget(self.load_btn)
        btn_row.addWidget(self.filename_label, stretch=1)
        layout.addLayout(btn_row)

        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSortingEnabled(False)  # keep row indices stable for matching
        layout.addWidget(self.table)

        self.count_label = QLabel("0 transactions | Selected sum: 0.00")
        layout.addWidget(self.count_label)

    def selected_row_indices(self) -> list:
        rows = self.table.selectionModel().selectedRows()
        return sorted(idx.row() for idx in rows)

    def refresh_count_label(self, selected_sum: float):
        total = len(self.model.dataframe())
        self.count_label.setText(f"{total} transactions | Selected sum: {selected_sum:,.2f}")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DCC Bank Reconciliation Tool (MVP) - Offline")
        self.resize(1200, 700)

        self.matched_records = []  # list of {"match_id", "a_rows", "b_rows"}
        self._next_match_id = 1

        self.panel_a = AccountPanel("Account A")
        self.panel_b = AccountPanel("Account B")

        self.panel_a.load_btn.clicked.connect(lambda: self._load_account(self.panel_a, "Account A"))
        self.panel_b.load_btn.clicked.connect(lambda: self._load_account(self.panel_b, "Account B"))

        self.panel_a.table.selectionModel().selectionChanged.connect(self._on_selection_changed)
        self.panel_b.table.selectionModel().selectionChanged.connect(self._on_selection_changed)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self.panel_a)
        splitter.addWidget(self.panel_b)

        # Bottom control bar
        control_bar = QHBoxLayout()
        self.sum_label = QLabel("Combined selected sum: 0.00")
        self.sum_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.match_btn = QPushButton("Match Selected (sum must = 0)")
        self.match_btn.setEnabled(False)
        self.match_btn.clicked.connect(self._match_selected)
        self.export_btn = QPushButton("Export Report...")
        self.export_btn.clicked.connect(self._export_report)

        control_bar.addWidget(self.sum_label, stretch=1)
        control_bar.addWidget(self.match_btn)
        control_bar.addWidget(self.export_btn)

        matched_info = QLabel("Matched pairs so far: 0")
        self.matched_info_label = matched_info

        central = QWidget()
        main_layout = QVBoxLayout(central)
        main_layout.addWidget(splitter, stretch=1)
        main_layout.addLayout(control_bar)
        main_layout.addWidget(matched_info)
        self.setCentralWidget(central)

    # ---------- File loading ----------

    def _load_account(self, panel: AccountPanel, label: str):
        filepath, _ = QFileDialog.getOpenFileName(
            self, f"Select {label} statement file", "",
            "Statement files (*.csv *.xlsx *.xls)"
        )
        if not filepath:
            return

        try:
            raw_df = load_raw_file(filepath)
        except Exception as e:
            QMessageBox.critical(self, "Error loading file", str(e))
            return

        dialog = MappingDialog(label, raw_df, self)
        if dialog.exec():
            standardized_df = dialog.get_result()
            panel.model.set_dataframe(standardized_df)
            panel.filename_label.setText(filepath.split("/")[-1])
            panel.refresh_count_label(0.0)

    # ---------- Selection / matching ----------

    def _on_selection_changed(self, *_):
        sum_a = self.panel_a.model.sum_of_rows(self.panel_a.selected_row_indices())
        sum_b = self.panel_b.model.sum_of_rows(self.panel_b.selected_row_indices())
        self.panel_a.refresh_count_label(sum_a)
        self.panel_b.refresh_count_label(sum_b)

        combined = sum_a + sum_b
        self.sum_label.setText(f"Combined selected sum: {combined:,.2f}")

        has_selection_both_sides = bool(self.panel_a.selected_row_indices()) and \
            bool(self.panel_b.selected_row_indices())
        is_zero = abs(combined) < ROUNDING_TOLERANCE

        if is_zero and has_selection_both_sides:
            self.sum_label.setStyleSheet("font-weight: bold; font-size: 14px; color: green;")
        else:
            self.sum_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #333;")

        self.match_btn.setEnabled(is_zero and has_selection_both_sides)

    def _match_selected(self):
        a_indices = self.panel_a.selected_row_indices()
        b_indices = self.panel_b.selected_row_indices()

        if not a_indices or not b_indices:
            return

        a_rows = self.panel_a.model.dataframe().iloc[a_indices].copy()
        b_rows = self.panel_b.model.dataframe().iloc[b_indices].copy()

        match_id = self._next_match_id
        self._next_match_id += 1

        self.matched_records.append({
            "match_id": match_id,
            "a_rows": a_rows,
            "b_rows": b_rows,
        })

        # Remove matched rows from both working models
        self.panel_a.model.remove_rows_by_index(a_indices)
        self.panel_b.model.remove_rows_by_index(b_indices)

        self.matched_info_label.setText(f"Matched pairs so far: {len(self.matched_records)}")
        self.match_btn.setEnabled(False)
        self.sum_label.setText("Combined selected sum: 0.00")
        self.panel_a.refresh_count_label(0.0)
        self.panel_b.refresh_count_label(0.0)

    # ---------- Export ----------

    def _export_report(self):
        if not self.matched_records and self.panel_a.model.dataframe().empty and self.panel_b.model.dataframe().empty:
            QMessageBox.information(self, "Nothing to export", "Load statements and perform matching first.")
            return

        filepath, _ = QFileDialog.getSaveFileName(
            self, "Save Reconciliation Report", "reconciliation_report.xlsx",
            "Excel files (*.xlsx)"
        )
        if not filepath:
            return

        try:
            generate_report(
                filepath,
                self.matched_records,
                self.panel_a.model.dataframe(),
                self.panel_b.model.dataframe(),
                account_a_name="Account A",
                account_b_name="Account B",
            )
        except Exception as e:
            QMessageBox.critical(self, "Error generating report", str(e))
            return

        QMessageBox.information(self, "Report generated", f"Report saved to:\n{filepath}")


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
