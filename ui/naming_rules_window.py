import os
import json
from copy import deepcopy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.naming_rules import DEFAULT_RULE, DEFAULT_SAMPLE_FILES, ensure_default_naming_data, test_rule_against_files


class NamingRulesWindow(QDialog):
    def __init__(self, project_name, project_data, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Naming Rules Manager - X4D Engineering Explorer - {project_name}")
        self.resize(1550, 950)
        self.setMinimumSize(1100, 700)
        self.setWindowModality(Qt.NonModal)
        self.setWindowFlags(
            self.windowFlags()
            | Qt.Window
            | Qt.WindowMaximizeButtonHint
            | Qt.WindowMinimizeButtonHint
        )

        self.project_name = project_name
        self.project_data = ensure_default_naming_data(project_data)
        self.current_rule_index = -1
        self.sample_files = list(DEFAULT_SAMPLE_FILES)

        self._build_ui()
        self.load_rules()
        if self.rules_table.rowCount() > 0:
            self.rules_table.selectRow(0)
            self.load_rule_to_form(0)

    def _build_ui(self):
        main_layout = QVBoxLayout(self)

        project_row = QHBoxLayout()
        project_label = QLabel("Client > Project:")
        project_label.setStyleSheet("font-weight: bold; color: #0d5fb8;")
        project_row.addWidget(project_label)
        project_name_label = QLabel(self.project_name)
        project_name_label.setStyleSheet("font-weight: bold; font-size: 11pt;")
        project_row.addWidget(project_name_label)
        project_row.addStretch(1)

        help_label = QLabel("Naming rules are project-level and apply to all repositories/search profiles inside this project.")
        help_label.setStyleSheet("color: #555;")
        project_row.addWidget(help_label)
        main_layout.addLayout(project_row)

        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter, stretch=1)

        splitter.addWidget(self._build_left_panel())
        splitter.addWidget(self._build_right_panel())
        splitter.setSizes([470, 1080])

        bottom = QHBoxLayout()
        bottom.addStretch(1)

        self.ok_btn = QPushButton("OK")
        self.ok_btn.clicked.connect(self.accept_changes)
        bottom.addWidget(self.ok_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        bottom.addWidget(self.cancel_btn)

        self.apply_btn = QPushButton("Apply")
        self.apply_btn.clicked.connect(self.apply_changes)
        bottom.addWidget(self.apply_btn)

        main_layout.addLayout(bottom)

    def _build_left_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)

        title = QLabel("1  Naming Rules")
        title.setStyleSheet("font-weight: bold; color: #0d5fb8; font-size: 11pt;")
        layout.addWidget(title)

        buttons = QHBoxLayout()
        self.new_rule_btn = QPushButton("+ New Rule")
        self.new_rule_btn.clicked.connect(self.new_rule)
        buttons.addWidget(self.new_rule_btn)

        self.copy_rule_btn = QPushButton("Copy")
        self.copy_rule_btn.clicked.connect(self.copy_rule)
        buttons.addWidget(self.copy_rule_btn)

        self.delete_rule_btn = QPushButton("Delete")
        self.delete_rule_btn.clicked.connect(self.delete_rule)
        buttons.addWidget(self.delete_rule_btn)

        self.import_btn = QPushButton("Import")
        self.import_btn.clicked.connect(self.import_rules)
        buttons.addWidget(self.import_btn)

        self.export_btn = QPushButton("Export")
        self.export_btn.clicked.connect(self.export_rules)
        buttons.addWidget(self.export_btn)

        layout.addLayout(buttons)

        self.search_rules = QLineEdit()
        self.search_rules.setPlaceholderText("Search rules...")
        self.search_rules.textChanged.connect(self.filter_rules)
        layout.addWidget(self.search_rules)

        self.rules_table = QTableWidget()
        self.rules_table.setColumnCount(3)
        self.rules_table.setHorizontalHeaderLabels(["Rule Name", "Enabled", "Priority"])
        self.rules_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.rules_table.verticalHeader().hide()
        self.rules_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.rules_table.setSelectionMode(QTableWidget.SingleSelection)
        self.rules_table.cellClicked.connect(lambda r, c: self.load_rule_to_form(r))
        layout.addWidget(self.rules_table, stretch=1)

        mode_group = QGroupBox("Execution")
        mode_layout = QGridLayout(mode_group)

        mode_layout.addWidget(QLabel("Rule Execution Mode"), 0, 0)
        self.rule_mode_combo = QComboBox()
        self.rule_mode_combo.addItems(["Include only matched files", "Include all files and mark unmatched"])
        self.rule_mode_combo.setCurrentText(self.project_data.get("rule_mode", "Include all files and mark unmatched"))
        mode_layout.addWidget(self.rule_mode_combo, 0, 1)

        mode_layout.addWidget(QLabel("Unmatched Files"), 1, 0)
        self.unmatched_combo = QComboBox()
        self.unmatched_combo.addItems(["Show in main grid", "Show in 'Unmatched' tab", "Exclude unmatched files"])
        self.unmatched_combo.setCurrentText(self.project_data.get("unmatched_mode", "Show in main grid"))
        mode_layout.addWidget(self.unmatched_combo, 1, 1)

        self.stop_if_no_match = QCheckBox("Stop scan if no rule matched")
        self.stop_if_no_match.setChecked(bool(self.project_data.get("stop_if_no_match", False)))
        mode_layout.addWidget(self.stop_if_no_match, 2, 1)

        layout.addWidget(mode_group)

        bottom_buttons = QHBoxLayout()
        test_all = QPushButton("Test All Rules")
        test_all.clicked.connect(self.test_pattern)
        bottom_buttons.addWidget(test_all)

        open_folder = QPushButton("Open Rules Folder")
        open_folder.clicked.connect(self.open_project_folder)
        bottom_buttons.addWidget(open_folder)

        layout.addLayout(bottom_buttons)

        return panel

    def _build_right_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)

        details_title = QLabel("2  Rule Details")
        details_title.setStyleSheet("font-weight: bold; color: #0d5fb8; font-size: 11pt;")
        layout.addWidget(details_title)

        form = QGridLayout()
        form.addWidget(QLabel("Rule Name:"), 0, 0)
        self.rule_name = QLineEdit()
        form.addWidget(self.rule_name, 0, 1)

        self.enabled = QCheckBox("Enabled")
        self.enabled.setChecked(True)
        form.addWidget(self.enabled, 0, 2)

        form.addWidget(QLabel("Priority:"), 0, 3)
        self.priority = QSpinBox()
        self.priority.setRange(1, 999)
        form.addWidget(self.priority, 0, 4)

        form.addWidget(QLabel("Description:"), 1, 0)
        self.description = QLineEdit()
        form.addWidget(self.description, 1, 1, 1, 4)

        layout.addLayout(form)

        pattern_title = QLabel("3  Regular Expression Pattern")
        pattern_title.setStyleSheet("font-weight: bold; color: #0d5fb8; font-size: 11pt;")
        layout.addWidget(pattern_title)

        pattern_row = QHBoxLayout()
        self.pattern_text = QTextEdit()
        self.pattern_text.setMinimumHeight(100)
        pattern_row.addWidget(self.pattern_text, stretch=1)

        pattern_buttons = QVBoxLayout()
        self.test_btn = QPushButton("▶ Test Pattern")
        self.test_btn.clicked.connect(self.test_pattern)
        pattern_buttons.addWidget(self.test_btn)

        self.ignore_case = QCheckBox("Ignore Case")
        self.ignore_case.setChecked(True)
        pattern_buttons.addWidget(self.ignore_case)

        self.multiline = QCheckBox("Multiline")
        pattern_buttons.addWidget(self.multiline)
        pattern_buttons.addStretch(1)

        pattern_row.addLayout(pattern_buttons)
        layout.addLayout(pattern_row)

        example_row = QHBoxLayout()
        example_row.addWidget(QLabel("Example:"))
        self.example = QLineEdit()
        self.example.setPlaceholderText("Example filename")
        example_row.addWidget(self.example, stretch=1)
        layout.addLayout(example_row)

        variables_title = QLabel("4  Variables / Fields to Extract")
        variables_title.setStyleSheet("font-weight: bold; color: #0d5fb8; font-size: 11pt;")
        layout.addWidget(variables_title)

        var_row = QHBoxLayout()
        self.variables_table = QTableWidget()
        self.variables_table.setColumnCount(6)
        self.variables_table.setHorizontalHeaderLabels(["Variable Name", "Description", "Type", "Required", "Allowed Values / Pattern", "Default"])
        self.variables_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.variables_table.verticalHeader().hide()
        var_row.addWidget(self.variables_table, stretch=1)

        var_buttons = QVBoxLayout()
        add_var = QPushButton("Add Variable")
        add_var.clicked.connect(self.add_variable)
        var_buttons.addWidget(add_var)

        del_var = QPushButton("Delete")
        del_var.clicked.connect(self.delete_variable)
        var_buttons.addWidget(del_var)

        var_buttons.addStretch(1)
        var_row.addLayout(var_buttons)
        layout.addLayout(var_row, stretch=1)

        preview_title = QLabel("5  Test / Preview")
        preview_title.setStyleSheet("font-weight: bold; color: #0d5fb8; font-size: 11pt;")
        layout.addWidget(preview_title)

        preview_note = QLabel(
            "Preview does not automatically show all project documents. "
            "Use Sample File Names, Load Files, or Use Current Grid from the active scan results."
        )
        preview_note.setStyleSheet("color: #555; font-size: 9pt;")
        layout.addWidget(preview_note)

        preview_buttons = QHBoxLayout()
        preview_buttons.addWidget(QLabel("Test with:"))

        self.test_with = QComboBox()
        self.test_with.addItems(["Sample File Names", "Loaded Files", "Current Main Grid"])
        self.test_with.setToolTip(
            "Sample File Names = built-in examples.\n"
            "Loaded Files = files selected in this window.\n"
            "Current Main Grid = files currently displayed in the main results grid."
        )
        preview_buttons.addWidget(self.test_with)

        load_files = QPushButton("Load Files...")
        load_files.clicked.connect(self.load_test_files)
        preview_buttons.addWidget(load_files)

        load_current_grid = QPushButton("Use Current Grid")
        load_current_grid.setToolTip("Load file names from the currently active scan results grid in the main window")
        load_current_grid.clicked.connect(self.load_current_main_grid_files)
        preview_buttons.addWidget(load_current_grid)

        clear_files = QPushButton("Clear")
        clear_files.clicked.connect(self.clear_test_files)
        preview_buttons.addWidget(clear_files)

        clear_filters = QPushButton("Clear Filters")
        clear_filters.clicked.connect(self.clear_preview_filters)
        preview_buttons.addWidget(clear_filters)

        self.loaded_count = QLabel(f"{len(self.sample_files)} file(s) loaded")
        preview_buttons.addWidget(self.loaded_count)

        preview_buttons.addStretch(1)
        preview_buttons.addWidget(QLabel("Matched:"))
        self.matched_count_label = QLabel("0")
        self.matched_count_label.setStyleSheet("color: green; font-weight: bold;")
        preview_buttons.addWidget(self.matched_count_label)

        preview_buttons.addWidget(QLabel("Not Matched:"))
        self.unmatched_count_label = QLabel("0")
        self.unmatched_count_label.setStyleSheet("color: red; font-weight: bold;")
        preview_buttons.addWidget(self.unmatched_count_label)

        layout.addLayout(preview_buttons)

        self.preview_table = QTableWidget()
        self.preview_table.setColumnCount(10)
        self.preview_table.setHorizontalHeaderLabels([
            "#", "File Name", "Matched", "ProjectNo", "Area", "Discipline",
            "DocumentType", "DocumentNumber", "Revision", "Rule Matched"
        ])
        self.preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.preview_table.horizontalHeader().setStretchLastSection(False)
        self.preview_table.verticalHeader().hide()

        self.preview_filter_table = QTableWidget()
        self.preview_filter_table.setColumnCount(self.preview_table.columnCount())
        self.preview_filter_table.setRowCount(1)
        self.preview_filter_table.setHorizontalHeaderLabels([""] * self.preview_table.columnCount())
        self.preview_filter_table.verticalHeader().hide()
        self.preview_filter_table.horizontalHeader().hide()
        self.preview_filter_table.setShowGrid(False)
        self.preview_filter_table.setFixedHeight(34)
        self.preview_filter_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.preview_filter_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        for col in range(self.preview_table.columnCount()):
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItem("")
            combo.setToolTip("Type text to filter, or select a top distinct value")
            combo.lineEdit().setPlaceholderText("Contains / select...")
            combo.currentTextChanged.connect(self.apply_preview_filter)
            self.preview_filter_table.setCellWidget(0, col, combo)

        self.preview_table.horizontalHeader().sectionResized.connect(
            lambda logical_index, old_size, new_size: self.preview_filter_table.setColumnWidth(logical_index, new_size)
        )
        self.preview_table.horizontalScrollBar().valueChanged.connect(self.preview_filter_table.horizontalScrollBar().setValue)
        self.preview_filter_table.horizontalScrollBar().valueChanged.connect(self.preview_table.horizontalScrollBar().setValue)

        layout.addWidget(self.preview_filter_table)
        layout.addWidget(self.preview_table, stretch=1)

        return panel

    def sync_preview_filter_widths(self):
        if not hasattr(self, "preview_filter_table"):
            return
        for col in range(self.preview_table.columnCount()):
            self.preview_filter_table.setColumnWidth(col, self.preview_table.columnWidth(col))

    def update_preview_filter_dropdown_values(self, max_values=10):
        if not hasattr(self, "preview_filter_table"):
            return

        for col in range(self.preview_table.columnCount()):
            combo = self.preview_filter_table.cellWidget(0, col)
            if not combo:
                continue

            current_text = combo.currentText()
            values = {}

            for row in range(self.preview_table.rowCount()):
                item = self.preview_table.item(row, col)
                if not item:
                    continue
                text = item.text().strip()
                if text:
                    values[text] = values.get(text, 0) + 1

            top_values = [
                value for value, count in sorted(values.items(), key=lambda x: (-x[1], x[0].lower()))
            ][:max_values]

            combo.blockSignals(True)
            combo.clear()
            combo.addItem("")
            for value in top_values:
                combo.addItem(value)
            combo.setCurrentText(current_text)
            combo.blockSignals(False)

        self.sync_preview_filter_widths()

    def apply_preview_filter(self):
        if not hasattr(self, "preview_filter_table"):
            return

        filters = []
        for col in range(self.preview_table.columnCount()):
            widget = self.preview_filter_table.cellWidget(0, col)
            filters.append(widget.currentText().strip().lower() if widget else "")

        if not any(filters):
            for row in range(self.preview_table.rowCount()):
                self.preview_table.setRowHidden(row, False)
            return

        for row in range(self.preview_table.rowCount()):
            show_row = True

            for col, filter_text in enumerate(filters):
                if not filter_text:
                    continue

                item = self.preview_table.item(row, col)
                cell_text = item.text().lower() if item else ""

                terms = [term for term in filter_text.split() if term]
                if not all(term in cell_text for term in terms):
                    show_row = False
                    break

            self.preview_table.setRowHidden(row, not show_row)

    def clear_preview_filters(self):
        if not hasattr(self, "preview_filter_table"):
            return

        for col in range(self.preview_filter_table.columnCount()):
            widget = self.preview_filter_table.cellWidget(0, col)
            if widget:
                widget.blockSignals(True)
                widget.setCurrentText("")
                widget.blockSignals(False)

        self.apply_preview_filter()


    def load_rules(self):
        rules = self.project_data.get("naming_rules", [])
        self.rules_table.setRowCount(0)

        for rule in rules:
            row = self.rules_table.rowCount()
            self.rules_table.insertRow(row)
            self.rules_table.setItem(row, 0, QTableWidgetItem(rule.get("name", "")))
            self.rules_table.setItem(row, 1, QTableWidgetItem("✓" if rule.get("enabled", True) else ""))
            self.rules_table.setItem(row, 2, QTableWidgetItem(str(rule.get("priority", ""))))

    def filter_rules(self):
        text = self.search_rules.text().strip().lower()
        for row in range(self.rules_table.rowCount()):
            item = self.rules_table.item(row, 0)
            visible = not text or (item and text in item.text().lower())
            self.rules_table.setRowHidden(row, not visible)

    def current_rule_from_form(self):
        variables = []
        for row in range(self.variables_table.rowCount()):
            required_widget = self.variables_table.cellWidget(row, 3)
            variables.append({
                "name": self.item_text(self.variables_table, row, 0),
                "description": self.item_text(self.variables_table, row, 1),
                "type": self.item_text(self.variables_table, row, 2) or "Text",
                "required": required_widget.isChecked() if required_widget else False,
                "allowed": self.item_text(self.variables_table, row, 4),
                "default": self.item_text(self.variables_table, row, 5),
            })

        return {
            "name": self.rule_name.text().strip() or "New Rule",
            "description": self.description.text().strip(),
            "enabled": self.enabled.isChecked(),
            "priority": self.priority.value(),
            "ignore_case": self.ignore_case.isChecked(),
            "multiline": self.multiline.isChecked(),
            "pattern": self.pattern_text.toPlainText().strip(),
            "example": self.example.text().strip(),
            "variables": variables,
        }

    def save_form_to_current_rule(self):
        if self.current_rule_index < 0:
            return
        rules = self.project_data.setdefault("naming_rules", [])
        if self.current_rule_index >= len(rules):
            return
        rules[self.current_rule_index] = self.current_rule_from_form()
        self.load_rules()
        if self.current_rule_index < self.rules_table.rowCount():
            self.rules_table.selectRow(self.current_rule_index)

    def load_rule_to_form(self, row):
        self.save_form_to_current_rule() if self.current_rule_index >= 0 and self.current_rule_index != row else None
        rules = self.project_data.get("naming_rules", [])
        if row < 0 or row >= len(rules):
            return

        self.current_rule_index = row
        rule = rules[row]

        self.rule_name.setText(rule.get("name", ""))
        self.description.setText(rule.get("description", ""))
        self.enabled.setChecked(bool(rule.get("enabled", True)))
        self.priority.setValue(int(rule.get("priority", 1)))
        self.ignore_case.setChecked(bool(rule.get("ignore_case", True)))
        self.multiline.setChecked(bool(rule.get("multiline", False)))
        self.pattern_text.setText(rule.get("pattern", ""))
        self.example.setText(rule.get("example", ""))

        self.variables_table.setRowCount(0)
        for var in rule.get("variables", []):
            self.add_variable_row(var)

        self.test_pattern()

    def add_variable_row(self, var=None):
        var = var or {"name": "", "description": "", "type": "Text", "required": False, "allowed": "", "default": ""}
        row = self.variables_table.rowCount()
        self.variables_table.insertRow(row)
        self.variables_table.setItem(row, 0, QTableWidgetItem(var.get("name", "")))
        self.variables_table.setItem(row, 1, QTableWidgetItem(var.get("description", "")))
        self.variables_table.setItem(row, 2, QTableWidgetItem(var.get("type", "Text")))

        cb = QCheckBox()
        cb.setChecked(bool(var.get("required", False)))
        cb.setStyleSheet("margin-left: 35%;")
        self.variables_table.setCellWidget(row, 3, cb)

        self.variables_table.setItem(row, 4, QTableWidgetItem(var.get("allowed", "")))
        self.variables_table.setItem(row, 5, QTableWidgetItem(var.get("default", "")))

    def add_variable(self):
        self.add_variable_row()

    def delete_variable(self):
        row = self.variables_table.currentRow()
        if row >= 0:
            self.variables_table.removeRow(row)

    def item_text(self, table, row, col):
        item = table.item(row, col)
        return item.text() if item else ""

    def new_rule(self):
        self.save_form_to_current_rule()
        rule = deepcopy(DEFAULT_RULE)
        rule["name"] = "New Naming Rule"
        rule["priority"] = len(self.project_data.get("naming_rules", [])) + 1
        self.project_data.setdefault("naming_rules", []).append(rule)
        self.load_rules()
        self.rules_table.selectRow(self.rules_table.rowCount() - 1)
        self.load_rule_to_form(self.rules_table.rowCount() - 1)

    def copy_rule(self):
        if self.current_rule_index < 0:
            return
        self.save_form_to_current_rule()
        rule = deepcopy(self.project_data["naming_rules"][self.current_rule_index])
        rule["name"] = rule.get("name", "Rule") + " Copy"
        rule["priority"] = len(self.project_data.get("naming_rules", [])) + 1
        self.project_data["naming_rules"].append(rule)
        self.load_rules()

    def delete_rule(self):
        row = self.rules_table.currentRow()
        if row < 0:
            return
        if QMessageBox.question(self, "Delete Rule", "Delete selected rule?") == QMessageBox.Yes:
            del self.project_data["naming_rules"][row]
            self.current_rule_index = -1
            self.load_rules()
            if self.rules_table.rowCount() > 0:
                self.rules_table.selectRow(0)
                self.load_rule_to_form(0)

    def test_pattern(self):
        rule = self.current_rule_from_form()
        results = test_rule_against_files(rule, self.sample_files, self.project_data)

        self.preview_table.setRowCount(0)
        matched = 0
        unmatched = 0

        for result in results:
            row = self.preview_table.rowCount()
            self.preview_table.insertRow(row)
            values = [
                result.get("#", ""),
                result.get("File Name", ""),
                result.get("Matched", ""),
                result.get("ProjectNo", ""),
                result.get("Area", ""),
                result.get("Discipline", ""),
                result.get("DocumentType", ""),
                result.get("DocumentNumber", ""),
                result.get("Revision", ""),
                result.get("Rule Matched", ""),
            ]
            for col, value in enumerate(values):
                self.preview_table.setItem(row, col, QTableWidgetItem(str(value)))

            if result.get("Matched") == "Yes":
                matched += 1
            else:
                unmatched += 1

        self.matched_count_label.setText(str(matched))
        self.unmatched_count_label.setText(str(unmatched))
        self.loaded_count.setText(f"{len(self.sample_files)} file(s) loaded")
        self.update_preview_filter_dropdown_values()
        self.apply_preview_filter()

        # Practical default column widths; user can adjust after this.
        widths = [45, 260, 90, 100, 90, 120, 130, 160, 100, 190]
        for col, width in enumerate(widths):
            if col < self.preview_table.columnCount():
                self.preview_table.setColumnWidth(col, width)
        self.sync_preview_filter_widths()

    def load_current_main_grid_files(self):
        parent = self.parent()
        if not parent or not hasattr(parent, "get_active_table"):
            QMessageBox.information(self, "Current Grid", "Main window is not available.")
            return

        table = parent.get_active_table()
        if table is None or table.rowCount() == 0:
            QMessageBox.information(self, "Current Grid", "No active scan results are available in the main grid.")
            return

        files = []
        for row in range(table.rowCount()):
            item = table.item(row, 0)  # File Name column
            if item:
                files.append(item.text())

        if not files:
            QMessageBox.information(self, "Current Grid", "No file names found in active grid.")
            return

        self.sample_files = files
        self.test_with.setCurrentText("Current Main Grid")
        self.test_pattern()


    def load_test_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Load Test Files")
        if files:
            self.sample_files = [os.path.basename(f) for f in files]
            self.test_with.setCurrentText("Loaded Files")
            self.test_pattern()

    def clear_test_files(self):
        self.sample_files = list(DEFAULT_SAMPLE_FILES)
        self.test_with.setCurrentText("Sample File Names")
        self.test_pattern()

    def import_rules(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Naming Rules", "", "JSON Files (*.json)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            rules = data.get("naming_rules", data if isinstance(data, list) else [])
            if isinstance(rules, list):
                self.project_data["naming_rules"] = rules
                self.load_rules()
        except Exception as exc:
            QMessageBox.warning(self, "Import Failed", str(exc))

    def export_rules(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Naming Rules", "naming_rules.json", "JSON Files (*.json)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"naming_rules": self.project_data.get("naming_rules", [])}, f, indent=4)

    def open_project_folder(self):
        parent = self.parent()
        if parent and hasattr(parent, "open_clients_folder"):
            parent.open_clients_folder()

    def apply_changes(self):
        self.save_form_to_current_rule()
        self.project_data["rule_mode"] = self.rule_mode_combo.currentText()
        self.project_data["unmatched_mode"] = self.unmatched_combo.currentText()
        self.project_data["stop_if_no_match"] = self.stop_if_no_match.isChecked()

        parent = self.parent()
        if parent:
            parent.project_data = self.project_data
            parent.project_dirty = True
            if hasattr(parent, "save_current_project_data"):
                parent.save_current_project_data()

    def accept_changes(self):
        self.apply_changes()
        self.accept()
