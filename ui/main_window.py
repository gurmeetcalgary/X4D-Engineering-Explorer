import os
import sys
import threading
import time
from datetime import datetime

from PySide6.QtCore import Qt, Signal, QObject, QSize
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QDialog,
)

from core.paths import APP_NAME, get_app_folder
from core.settings import load_settings, save_settings
from core.client_store import list_clients, load_client, save_client, create_client, delete_client, rename_client, list_projects, load_project, save_project, create_project, delete_project, rename_project
from core.snapshots import save_snapshot_if_changed
from explorer.file_types import (
    load_file_extensions,
    load_presets,
    flatten_extension_definitions,
    get_preset_labels,
    get_selected_extensions,
)
from explorer.scan_engine import scan_locations
from reports.excel_export import export_table_to_excel
from ui.naming_rules_window import NamingRulesWindow
from core.naming_rules import ensure_default_naming_data, match_file, METADATA_COLUMNS
from ui.styles import (
    SCAN_BUTTON_STYLE,
    STOP_BUTTON_STYLE,
    EXPORT_BUTTON_STYLE,
    SECONDARY_BUTTON_STYLE,
    SMALL_ICON_BUTTON_STYLE,
    GROUP_STYLE,
)

BASE_COLUMNS = [
    "File Name",
    "Extension",
    "Folder Path",
    "Size MB",
    "Type",
    "Date Modified",
    "Date Created",
    "Attributes",
    "Full Path",
]

COLUMNS = BASE_COLUMNS + METADATA_COLUMNS

VISIBLE_COLUMNS = 8


class ScanSignals(QObject):
    row_found = Signal(tuple)
    status = Signal(str)
    finished = Signal(str, int)


class GridWindow(QDialog):
    def __init__(self, title, source_table, parent=None):
        super().__init__(parent)
        self.main_window = parent
        self.setWindowTitle(f"{title} - Detached Grid")
        self.resize(1600, 900)

        layout = QVBoxLayout(self)

        self.filter_table = QTableWidget()
        self.filter_table.setColumnCount(source_table.columnCount())
        self.filter_table.setRowCount(1)
        self.filter_table.setHorizontalHeaderLabels([""] * source_table.columnCount())
        self.filter_table.verticalHeader().hide()
        self.filter_table.horizontalHeader().hide()
        self.filter_table.setShowGrid(False)
        self.filter_table.setFrameShape(QFrame.NoFrame)
        self.filter_table.setFixedHeight(34)
        self.filter_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.filter_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.table = QTableWidget()
        self.table.setColumnCount(source_table.columnCount())
        self.table.setRowCount(source_table.rowCount())

        headers = []
        for col in range(source_table.columnCount()):
            header_item = source_table.horizontalHeaderItem(col)
            headers.append(header_item.text() if header_item else f"Column {col + 1}")

        self.table.setHorizontalHeaderLabels(headers)
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.cellClicked.connect(self.on_detached_cell_clicked)
        self.table.cellDoubleClicked.connect(self.on_detached_cell_double_clicked)

        for row in range(source_table.rowCount()):
            self.table.setRowHidden(row, source_table.isRowHidden(row))
            for col in range(source_table.columnCount()):
                src = source_table.item(row, col)
                if src:
                    self.table.setItem(row, col, QTableWidgetItem(src.text()))

        for col in range(source_table.columnCount()):
            self.table.setColumnWidth(col, source_table.columnWidth(col))
            self.table.setColumnHidden(col, source_table.isColumnHidden(col))

            combo = QComboBox()
            combo.setEditable(True)
            combo.addItem("")
            combo.setToolTip("Type text to filter, or select one of the top distinct values")
            combo.lineEdit().setPlaceholderText("Contains / select...")
            combo.currentTextChanged.connect(self.apply_filter)
            self.filter_table.setCellWidget(0, col, combo)
            self.filter_table.setColumnWidth(col, self.table.columnWidth(col))
            self.filter_table.setColumnHidden(col, self.table.isColumnHidden(col))

        self.table.horizontalHeader().sectionResized.connect(
            lambda logical_index, old_size, new_size: self.filter_table.setColumnWidth(logical_index, new_size)
        )
        self.table.horizontalScrollBar().valueChanged.connect(self.filter_table.horizontalScrollBar().setValue)
        self.filter_table.horizontalScrollBar().valueChanged.connect(self.table.horizontalScrollBar().setValue)

        self.update_filter_dropdown_values()

        layout.addWidget(self.filter_table)
        layout.addWidget(self.table, stretch=1)

    def get_full_path_from_row(self, row):
        # Full Path is hidden column 8 in the main grid design.
        full_path_col = 8
        item = self.table.item(row, full_path_col)
        return item.text() if item else ""

    def on_detached_cell_clicked(self, row, col):
        item = self.table.item(row, col)
        if item:
            QApplication.clipboard().setText(item.text())

        full_path = self.get_full_path_from_row(row)

        if self.main_window and full_path:
            self.main_window.selected_file_path = full_path

            # Update the main information panel, using the detached row values.
            def value(c):
                i = self.table.item(row, c)
                return i.text() if i else ""

            info = (
                f"File Name:\n{value(0)}\n\n"
                f"Full Path:\n{full_path}\n\n"
                f"Extension:\n{value(1)}\n\n"
                f"Type:\n{value(4)}\n\n"
                f"Size:\n{value(3)} MB\n\n"
                f"Date Modified:\n{value(5)}\n\n"
                f"Date Created:\n{value(6)}\n\n"
                f"Attributes:\n{value(7)}\n\n"
                f"Folder:\n{value(2)}"
            )

            if hasattr(self.main_window, "info_text"):
                self.main_window.info_text.setText(info)

            if hasattr(self.main_window, "status"):
                self.main_window.status.showMessage(
                    "Detached grid selection synced. Click OPEN in the main window to open this file."
                )

    def on_detached_cell_double_clicked(self, row, col):
        self.on_detached_cell_clicked(row, col)
        full_path = self.get_full_path_from_row(row)

        if self.main_window and full_path:
            self.main_window.open_file_native(full_path)


    def update_filter_dropdown_values(self, max_values=10):
        for col in range(self.table.columnCount()):
            combo = self.filter_table.cellWidget(0, col)
            if not combo:
                continue

            current_text = combo.currentText()
            values = {}

            for row in range(self.table.rowCount()):
                item = self.table.item(row, col)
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

    def apply_filter(self):
        filters = []
        for col in range(self.table.columnCount()):
            widget = self.filter_table.cellWidget(0, col)
            filters.append(widget.currentText().strip().lower() if widget else "")

        if not any(filters):
            for row in range(self.table.rowCount()):
                self.table.setRowHidden(row, False)
            return

        for row in range(self.table.rowCount()):
            show_row = True

            for col, filter_text in enumerate(filters):
                if not filter_text:
                    continue

                item = self.table.item(row, col)
                cell_text = item.text().lower() if item else ""
                terms = [term for term in filter_text.split() if term]

                if not all(term in cell_text for term in terms):
                    show_row = False
                    break

            self.table.setRowHidden(row, not show_row)

class X4DEngineeringExplorer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1650, 950)

        self.extension_definitions = load_file_extensions()
        self.presets = load_presets()
        self.flattened_extensions = flatten_extension_definitions(self.extension_definitions)

        self.settings = load_settings()
        self.current_client = self.settings.get("last_client", "Default Client")
        self.current_project = self.settings.get("last_project", "Default Project")
        self.client_data = load_client(self.current_client)
        self.project_data = ensure_default_naming_data(load_project(self.current_client, self.current_project))
        self.search_locations = self.settings.get("search_locations", [])
        self.folder_sets = self.project_data.get("repositories", {})
        self.saved_searches = self.folder_sets

        self.stop_scan = False
        self.scan_thread = None
        self.update_window_context_title()
        self.loading_settings = False
        self.grid_maximized = False
        self.selected_file_path = ""
        self.project_dirty = False
        self.repository_dirty = False

        self.extension_checks = {}
        self.grid_filter_edits = []

        self._build_ui()
        self._load_settings_to_ui()

    # ---------- UI Helpers ----------

    def icon_path(self, icon_file):
        return os.path.join(get_app_folder(), "resources", "icons", icon_file)

    def app_icon(self, icon_file):
        path = self.icon_path(icon_file)
        if os.path.exists(path):
            return QIcon(path)
        return QIcon()

    def make_icon_button(self, tooltip, callback, icon_file=None, text="", width=38, height=34):
        button = QPushButton(text)
        button.setToolTip(tooltip)
        button.setFixedWidth(width)
        button.setMinimumHeight(height)
        button.setStyleSheet(SMALL_ICON_BUTTON_STYLE)
        if icon_file:
            button.setIcon(self.app_icon(icon_file))
            button.setIconSize(QSize(24, 24))
        button.clicked.connect(callback)
        return button

    def make_action_button(self, text, tooltip, callback, style_sheet, icon_file=None):
        button = QPushButton(text)
        button.setToolTip(tooltip)
        button.setStyleSheet(style_sheet)
        if icon_file:
            button.setIcon(self.app_icon(icon_file))
            button.setIconSize(QSize(22, 22))
        button.clicked.connect(callback)
        return button

    # ---------- Main UI ----------

    def _build_ui(self):
        self._build_menu()

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(8, 6, 8, 4)
        root_layout.setSpacing(6)

        main_splitter = QSplitter(Qt.Horizontal)
        root_layout.addWidget(main_splitter, stretch=1)

        left_workspace = QWidget()
        left_layout = QVBoxLayout(left_workspace)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        self.left_splitter = QSplitter(Qt.Vertical)
        left_layout.addWidget(self.left_splitter, stretch=1)

        self.top_area = self._build_top_area()
        self.results_area = self._build_results_area()

        self.left_splitter.addWidget(self.top_area)
        self.left_splitter.addWidget(self.results_area)
        self.left_splitter.setSizes([520, 430])

        self.right_panel = self._build_right_panel()

        main_splitter.addWidget(left_workspace)
        main_splitter.addWidget(self.right_panel)
        main_splitter.setSizes([1320, 310])

        self.setCentralWidget(root)

        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("Ready")

    def _build_menu(self):
        file_menu = self.menuBar().addMenu("File")

        scan_action = QAction("Scan Files", self)
        scan_action.triggered.connect(self.start_scan)
        file_menu.addAction(scan_action)

        export_action = QAction("Export Active Tab", self)
        export_action.triggered.connect(self.export_active_tab)
        file_menu.addAction(export_action)

        file_menu.addSeparator()

        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        self.menuBar().addMenu("Project")

        view_menu = self.menuBar().addMenu("View")


        detach_grid_action = QAction("Detach Grid", self)
        detach_grid_action.triggered.connect(self.open_active_grid_window)
        view_menu.addAction(detach_grid_action)

        tools_menu = self.menuBar().addMenu("Tools")

        save_action = QAction("Save Settings", self)
        save_action.triggered.connect(self.save_current_settings)
        tools_menu.addAction(save_action)

        snapshot_action = QAction("Open Snapshot Store", self)
        snapshot_action.triggered.connect(self.open_snapshot_store)
        tools_menu.addAction(snapshot_action)

        projects_folder_action = QAction("Open Clients Folder", self)
        projects_folder_action.triggered.connect(self.open_clients_folder)
        tools_menu.addAction(projects_folder_action)

        self.menuBar().addMenu("Help")

    def _build_top_area(self):
        top = QWidget()
        layout = QVBoxLayout(top)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        project_row = QHBoxLayout()
        project_row.addWidget(QLabel("Client:"))

        self.client_combo = QComboBox()
        self.client_combo.setMinimumWidth(360)
        self.client_combo.currentTextChanged.connect(self.on_client_changed)
        project_row.addWidget(self.client_combo, stretch=1)

        project_row.addWidget(self.make_icon_button("New Client", self.new_client, "add_folder.svg"))
        project_row.addWidget(self.make_icon_button("Save Client", self.save_current_client_data, "save.svg"))
        project_row.addWidget(self.make_icon_button("Rename Client", self.rename_current_client, "rename.svg"))
        project_row.addWidget(self.make_icon_button("Delete Client", self.delete_current_client, "delete.svg"))
        project_row.addWidget(QPushButton("Naming Rules", clicked=self.open_naming_rules_placeholder))

        layout.addLayout(project_row)

        x4d_project_row = QHBoxLayout()
        x4d_project_row.addWidget(QLabel("Project:"))

        self.project_combo = QComboBox()
        self.project_combo.setMinimumWidth(460)
        self.project_combo.currentTextChanged.connect(self.on_project_changed)
        x4d_project_row.addWidget(self.project_combo, stretch=1)

        x4d_project_row.addWidget(self.make_icon_button("New Project", self.new_project, "add_folder.svg"))
        x4d_project_row.addWidget(self.make_icon_button("Save Project", self.save_current_project_data, "save.svg"))
        x4d_project_row.addWidget(self.make_icon_button("Rename Project", self.rename_current_project, "rename.svg"))
        x4d_project_row.addWidget(self.make_icon_button("Delete Project", self.delete_current_project, "delete.svg"))

        layout.addLayout(x4d_project_row)

        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel("Project Folders:"))

        self.folder_set_combo = QComboBox()
        self.folder_set_combo.setMinimumWidth(460)
        self.folder_set_combo.currentTextChanged.connect(self.on_repository_changed)
        folder_row.addWidget(self.folder_set_combo, stretch=1)

        folder_row.addWidget(self.make_icon_button("New Repository", self.new_repository, "add_folder.svg"))
        folder_row.addWidget(self.make_icon_button("Save Repository", self.save_current_repository, "save.svg"))
        folder_row.addWidget(self.make_icon_button("Rename Repository", self.rename_current_repository, "rename.svg"))
        folder_row.addWidget(self.make_icon_button("Delete Repository", self.delete_selected_folder_set, "delete.svg"))

        folder_row.addSpacing(6)

        layout.addLayout(folder_row)
        layout.addWidget(self._hline())

        upper_split = QSplitter(Qt.Horizontal)
        layout.addWidget(upper_split, stretch=1)

        self.locations_panel = self._build_locations_panel()
        self.filter_panel = self._build_filter_panel()

        upper_split.addWidget(self.locations_panel)
        upper_split.addWidget(self.filter_panel)
        upper_split.setSizes([350, 950])

        return top

    def _build_locations_panel(self):
        panel = QGroupBox("SEARCH LOCATIONS")
        panel.setStyleSheet(GROUP_STYLE)
        layout = QVBoxLayout(panel)
        layout.setSpacing(6)

        self.location_list = QListWidget()
        self.location_list.setMinimumHeight(180)
        layout.addWidget(self.location_list, stretch=1)

        button_row = QHBoxLayout()
        button_row.setSpacing(8)

        self.add_folder_btn = self.make_icon_button("Add Search Folder", self.add_folder, "add_folder.svg", width=58, height=44)
        self.remove_folder_btn = self.make_icon_button("Remove Selected Folder", self.remove_selected_folder, "remove_folder.svg", width=58, height=44)
        self.clear_locations_btn = self.make_icon_button("Clear All Search Locations", self.clear_locations, "clear.svg", width=58, height=44)

        button_row.addWidget(self._command_stack(self.add_folder_btn, "Add Folder"))
        button_row.addWidget(self._command_stack(self.remove_folder_btn, "Remove\nSelected"))
        button_row.addWidget(self._command_stack(self.clear_locations_btn, "Clear All"))
        button_row.addStretch(1)

        layout.addLayout(button_row)
        return panel

    def _command_stack(self, button, label_text):
        wrapper = QWidget()
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        label = QLabel(label_text)
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("font-size: 8pt;")
        layout.addWidget(button, alignment=Qt.AlignCenter)
        layout.addWidget(label)
        return wrapper

    def _build_filter_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        saved_row = QHBoxLayout()
        saved_label = QLabel("REPOSITORY / SEARCH:")
        saved_label.setStyleSheet("font-weight: bold;")
        saved_row.addWidget(saved_label)

        self.saved_search_combo = QComboBox()
        self.saved_search_combo.setMinimumWidth(420)
        self.saved_search_combo.currentTextChanged.connect(self.on_saved_search_changed)
        saved_row.addWidget(self.saved_search_combo, stretch=1)

        saved_row.addWidget(self.make_icon_button("New Saved Search", self.new_saved_search, "add_folder.svg"))
        saved_row.addWidget(self.make_icon_button("Save Saved Search", self.save_current_saved_search, "save.svg"))
        saved_row.addWidget(self.make_icon_button("Rename / Update Saved Search", self.rename_current_saved_search, "rename.svg"))
        saved_row.addWidget(self.make_icon_button("Delete Saved Search", self.delete_selected_saved_search, "delete.svg"))

        saved_row.addSpacing(6)

        layout.addLayout(saved_row)

        preset_row = QHBoxLayout()
        preset_label = QLabel("PRESET:")
        preset_label.setStyleSheet("font-weight: bold;")
        preset_row.addWidget(preset_label)

        self.file_type_preset = QComboBox()
        self.file_type_preset.addItems(self.presets.keys())
        self.file_type_preset.currentTextChanged.connect(self.on_preset_changed)
        preset_row.addWidget(self.file_type_preset, stretch=1)

        preset_row.addWidget(QPushButton("All", clicked=self.select_all_extensions))
        preset_row.addWidget(QPushButton("None", clicked=self.select_no_extensions))
        preset_row.addWidget(QPushButton("Invert", clicked=self.invert_extensions))

        layout.addLayout(preset_row)

        extension_title = QLabel("EXTENSION FILTERS")
        extension_title.setStyleSheet("font-weight: bold; font-size: 10pt;")
        layout.addWidget(extension_title)

        self.extension_scroll = QScrollArea()
        self.extension_scroll.setWidgetResizable(True)
        self.extension_scroll.setFrameShape(QFrame.NoFrame)

        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(2, 2, 2, 2)
        scroll_layout.setSpacing(2)

        for category, items in self.extension_definitions.items():
            group_box = QGroupBox(f"{category} ({len(items)})")
            group_box.setStyleSheet("""
                QGroupBox {
                    border: 1px solid #dedede;
                    border-radius: 4px;
                    margin-top: 7px;
                    padding-top: 7px;
                    font-size: 9pt;
                }
                QGroupBox::title {
                    subcontrol-origin: margin;
                    left: 8px;
                    padding: 0 3px;
                }
            """)
            grid = QGridLayout(group_box)
            grid.setContentsMargins(8, 8, 8, 4)
            grid.setHorizontalSpacing(18)
            grid.setVerticalSpacing(2)

            row = 0
            col = 0
            for label, extensions in items.items():
                ext_display = ", ".join([e if e else "(blank)" for e in extensions])
                cb = QCheckBox(f"{label} ({ext_display})")
                cb.setChecked(False)
                cb.stateChanged.connect(self.mark_custom_preset)
                self.extension_checks[label] = cb
                grid.addWidget(cb, row, col)
                col += 1
                if col >= 6:
                    col = 0
                    row += 1

            scroll_layout.addWidget(group_box)

        self.extension_scroll.setWidget(scroll_content)
        layout.addWidget(self.extension_scroll, stretch=1)

        custom_row = QHBoxLayout()
        custom_row.addWidget(QLabel("Custom Extensions:"))
        self.custom_extensions = QLineEdit()
        self.custom_extensions.setPlaceholderText("e.g. .eprj, .pid, .bak, .xml, blank")
        custom_row.addWidget(self.custom_extensions, stretch=1)
        layout.addLayout(custom_row)

        action_row = QHBoxLayout()
        action_row.addStretch(1)

        self.scan_btn = self.make_action_button("Scan Files", "Scan selected folders using selected extensions", self.start_scan, SCAN_BUTTON_STYLE, "search.svg")
        self.stop_btn = self.make_action_button("Stop Scan", "Stop the current scan", self.stop_scan_now, STOP_BUTTON_STYLE, "stop.svg")
        self.export_btn = self.make_action_button("Export", "Export active result grid to Excel", self.export_active_tab, EXPORT_BUTTON_STYLE, "export.svg")
        self.detach_grid_btn = self.make_action_button("Detach Grid", "Open active result grid with filters in a separate resizable window", self.open_active_grid_window, SECONDARY_BUTTON_STYLE, "detach_grid.svg")

        action_row.addWidget(self.scan_btn)
        action_row.addWidget(self.stop_btn)
        action_row.addWidget(self.export_btn)
        action_row.addWidget(self.detach_grid_btn)

        layout.addLayout(action_row)
        return panel

    def _build_results_area(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(lambda index: self.apply_active_grid_filter())
        layout.addWidget(self.tabs, stretch=1)

        return panel

    def _build_right_panel(self):
        panel = QWidget()
        panel.setMinimumWidth(280)
        panel.setMaximumWidth(380)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 2, 2, 0)
        layout.setSpacing(8)

        title = QLabel("SELECTED FILE INFORMATION")
        title.setStyleSheet("font-weight: bold; font-size: 10pt;")
        layout.addWidget(title)

        self.info_text = QTextEdit()
        self.info_text.setReadOnly(True)
        self.info_text.setMinimumHeight(240)
        self.info_text.setText(
            "Select a file from the results grid.\n\n"
            "Grid filters are editable drop-downs showing top distinct values. You can type text or select from the list. Clicking any grid cell copies its value to the clipboard."
        )
        layout.addWidget(self.info_text, stretch=1)

        self.open_native_btn = QPushButton("OPEN")
        self.open_native_btn.setToolTip("Open selected file using its native Windows application")
        self.open_native_btn.setIcon(self.app_icon("open.svg"))
        self.open_native_btn.setIconSize(QSize(24, 24))
        self.open_native_btn.setStyleSheet("""
            QPushButton {
                background-color: #0d6fd1;
                color: white;
                font-size: 13pt;
                font-weight: bold;
                min-height: 42px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #0b5fb3;
            }
        """)
        self.open_native_btn.clicked.connect(self.open_selected_native)
        layout.addWidget(self.open_native_btn)

        recent_title = QLabel("RECENT FILES")
        recent_title.setStyleSheet("font-weight: bold; font-size: 10pt;")
        layout.addWidget(recent_title)

        self.opened_docs = QListWidget()
        self.opened_docs.itemDoubleClicked.connect(lambda item: self.open_file_native(item.text()))
        layout.addWidget(self.opened_docs, stretch=1)

        recent_buttons = QHBoxLayout()
        self.clear_recent_btn = QPushButton("Clear List")
        self.clear_recent_btn.clicked.connect(self.opened_docs.clear)
        recent_buttons.addWidget(self.clear_recent_btn)

        self.open_folder_btn = QPushButton("Open Folder")
        self.open_folder_btn.clicked.connect(self.open_selected_folder)
        recent_buttons.addWidget(self.open_folder_btn)

        layout.addLayout(recent_buttons)

        return panel

    def _hline(self):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        return line


    def update_window_context_title(self):
        project = getattr(self, "current_project", "") or "No Project"
        repository = self.folder_set_combo.currentText() if hasattr(self, "folder_set_combo") else ""
        saved_search = self.saved_search_combo.currentText() if hasattr(self, "saved_search_combo") else ""

        parts = [project]
        if repository:
            parts.append(repository)
        if saved_search:
            parts.append(saved_search)

        self.setWindowTitle(f"{APP_NAME} — {' > '.join(parts)}")


    # ---------- Projects ----------

    def refresh_project_combo(self):
        if not hasattr(self, "project_combo"):
            return

        current = getattr(self, "current_project", "") or self.settings.get("last_project", "Default Project")
        projects = list_projects()

        if current not in projects:
            current = "Default Project"

        self.project_combo.blockSignals(True)
        self.project_combo.clear()
        self.project_combo.addItems(projects)

        idx = self.project_combo.findText(current)
        if idx >= 0:
            self.project_combo.setCurrentIndex(idx)

        self.project_combo.blockSignals(False)
        self.current_project = current

    def on_project_changed(self, project_name):
        if self.loading_settings or not project_name or project_name == getattr(self, "current_project", ""):
            return

        if hasattr(self, "naming_rules_windows") and self.naming_rules_windows:
            QMessageBox.information(
                self,
                "Naming Rules Open",
                "Please close the Naming Rules window before changing the Project.\n\n"
                "You can still change Repository and Saved Search while Naming Rules is open."
            )
            self.project_combo.blockSignals(True)
            idx = self.project_combo.findText(getattr(self, "current_project", ""))
            if idx >= 0:
                self.project_combo.setCurrentIndex(idx)
            self.project_combo.blockSignals(False)
            return
        self.save_current_project_data()
        self.current_project = project_name
        self.project_data = ensure_default_naming_data(load_project(project_name))
        self.folder_sets = self.project_data.get("repositories", {})
        self.saved_searches = self.project_data.get("saved_searches", {})
        self.search_locations = []
        self.refresh_project_combo()
        if hasattr(self, "project_combo"):
            idx = self.project_combo.findText(name)
            if idx >= 0:
                self.project_combo.blockSignals(True)
                self.project_combo.setCurrentIndex(idx)
                self.project_combo.blockSignals(False)
        self.refresh_folder_set_combo()
        self.refresh_saved_search_combo()
        self.refresh_location_list()
        self.settings["last_project"] = self.current_project
        save_settings(self.settings)
        self.project_dirty = False
        self.repository_dirty = False
        self.update_window_context_title()
        self.status.showMessage(f"Project loaded: {self.current_project}")

    def save_current_project_data(self):
        if not hasattr(self, "current_project"):
            return

        # Ensure the active Project name is synchronized from the dropdown.
        combo_name = self.project_combo.currentText().strip() if hasattr(self, "project_combo") else ""
        if combo_name:
            self.current_project = combo_name

        self.project_data["repositories"] = self.folder_sets
        self.project_data["saved_searches"] = self.saved_searches
        self.project_data.setdefault("project_info", {})
        self.project_data["project_info"]["name"] = self.current_project

        save_project(self.current_project, self.project_data)

        self.settings["last_project"] = self.current_project
        self.settings["last_folder_set"] = self.folder_set_combo.currentText() if hasattr(self, "folder_set_combo") else ""
        self.settings["last_saved_search"] = self.saved_search_combo.currentText() if hasattr(self, "saved_search_combo") else ""
        save_settings(self.settings)

        self.project_dirty = False
        self.repository_dirty = False
        self.update_window_context_title()
        self.status.showMessage(f"Project saved: {self.current_project}")

    def new_project(self):
        name, ok = QInputDialog.getText(self, "New Project", "Enter project name:")
        if not ok or not name.strip():
            return
        name = name.strip()
        create_project(name)
        self.current_project = name
        self.project_data = ensure_default_naming_data(load_project(name))
        self.folder_sets = self.project_data.get("repositories", {})
        self.saved_searches = self.project_data.get("saved_searches", {})
        self.search_locations = []
        self.refresh_client_combo()
        self.refresh_project_combo()
        self.refresh_folder_set_combo()
        self.refresh_saved_search_combo()
        self.refresh_location_list()
        self.save_current_settings()
        self.project_dirty = False
        self.repository_dirty = False
        self.status.showMessage(f"Project created: {name}")

    def rename_current_project(self):
        current_name = self.project_combo.currentText().strip() if hasattr(self, "project_combo") else self.current_project

        if not current_name:
            QMessageBox.information(self, "Rename Project", "Please select a project first.")
            return

        new_name, ok = QInputDialog.getText(
            self,
            "Rename Project",
            "Project name:",
            text=current_name
        )

        if not ok:
            return

        new_name = new_name.strip()
        if not new_name:
            return

        if new_name != current_name and new_name in list_projects():
            QMessageBox.warning(self, "Duplicate Project", f"A project named '{new_name}' already exists.")
            return

        self.save_current_project_data()

        try:
            rename_project(current_name, new_name)
        except Exception as exc:
            QMessageBox.warning(self, "Rename Project Failed", str(exc))
            return

        self.current_project = new_name
        self.project_data = ensure_default_naming_data(load_project(new_name))
        self.folder_sets = self.project_data.get("repositories", {})
        self.saved_searches = self.project_data.get("saved_searches", {})

        self.refresh_project_combo()
        idx = self.project_combo.findText(new_name)
        if idx >= 0:
            self.project_combo.blockSignals(True)
            self.project_combo.setCurrentIndex(idx)
            self.project_combo.blockSignals(False)

        self.refresh_folder_set_combo()
        self.refresh_saved_search_combo()
        self.refresh_location_list()

        self.settings["last_project"] = new_name
        save_settings(self.settings)

        self.project_dirty = False
        self.repository_dirty = False
        self.status.showMessage(f"Project renamed: {new_name}")


    def delete_current_project(self):
        name = self.project_combo.currentText().strip()
        if not name or name == "Default Project":
            QMessageBox.information(self, "Delete Project", "Default Project cannot be deleted.")
            return
        if QMessageBox.question(self, "Delete Project", f"Delete project '{name}' and all project settings?") == QMessageBox.Yes:
            delete_project(name)
            self.current_project = "Default Project"
            self.project_data = ensure_default_naming_data(load_project(self.current_client, self.current_project))
            self.folder_sets = self.project_data.get("repositories", {})
            self.saved_searches = self.project_data.get("saved_searches", {})
            self.search_locations = []
            self.refresh_project_combo()
            self.refresh_folder_set_combo()
            self.refresh_saved_search_combo()
            self.refresh_location_list()
            self.save_current_settings()

    def open_naming_rules_placeholder(self):
        self.project_data = ensure_default_naming_data(self.project_data)

        # Keep Naming Rules Manager non-modal so the main Explorer window remains usable.
        dialog = NamingRulesWindow(f'{self.current_client} > {self.current_project}', self.project_data, self)
        dialog.setModal(False)
        dialog.setWindowModality(Qt.NonModal)

        if not hasattr(self, "naming_rules_windows"):
            self.naming_rules_windows = []

        self.naming_rules_windows.append(dialog)

        def on_finished(result):
            if result == QDialog.Accepted:
                self.project_data = dialog.project_data
                self.project_dirty = True
                self.save_current_project_data()
                self.status.showMessage("Naming rules saved.")
            try:
                self.naming_rules_windows.remove(dialog)
            except ValueError:
                pass

        dialog.finished.connect(on_finished)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()





    # ---------- Client / Project Hierarchy ----------

    def refresh_client_combo(self):
        if not hasattr(self, "client_combo"):
            return
        current = getattr(self, "current_client", "") or self.settings.get("last_client", "Default Client")
        clients = list_clients()
        if current not in clients:
            current = "Default Client"
        self.client_combo.blockSignals(True)
        self.client_combo.clear()
        self.client_combo.addItems(clients)
        idx = self.client_combo.findText(current)
        if idx >= 0:
            self.client_combo.setCurrentIndex(idx)
        self.client_combo.blockSignals(False)
        self.current_client = current

    def refresh_project_combo(self):
        if not hasattr(self, "project_combo"):
            return
        current = getattr(self, "current_project", "") or self.settings.get("last_project", "Default Project")
        projects = list_projects(getattr(self, "current_client", "Default Client"))
        if not projects:
            create_project(self.current_client, "Default Project")
            projects = list_projects(self.current_client)
        if current not in projects:
            current = projects[0]
        self.project_combo.blockSignals(True)
        self.project_combo.clear()
        self.project_combo.addItems(projects)
        idx = self.project_combo.findText(current)
        if idx >= 0:
            self.project_combo.setCurrentIndex(idx)
        self.project_combo.blockSignals(False)
        self.current_project = current

    def on_client_changed(self, client_name):
        if self.loading_settings or not client_name or client_name == getattr(self, "current_client", ""):
            return
        if hasattr(self, "naming_rules_windows") and self.naming_rules_windows:
            QMessageBox.information(self, "Naming Rules Open", "Please close Naming Rules before changing Client.")
            self.refresh_client_combo()
            return
        self.save_current_project_data()
        self.current_client = client_name
        self.client_data = load_client(client_name)
        self.refresh_project_combo()
        self.project_data = ensure_default_naming_data(load_project(self.current_client, self.current_project))
        self.folder_sets = self.project_data.get("repositories", {})
        self.saved_searches = self.folder_sets
        self.search_locations = []
        self.refresh_folder_set_combo()
        self.refresh_saved_search_combo()
        self.refresh_location_list()
        self.settings["last_client"] = self.current_client
        self.settings["last_project"] = self.current_project
        save_settings(self.settings)
        self.update_window_context_title()
        self.status.showMessage(f"Client loaded: {self.current_client}")

    def on_project_changed(self, project_name):
        if self.loading_settings or not project_name or project_name == getattr(self, "current_project", ""):
            return
        if hasattr(self, "naming_rules_windows") and self.naming_rules_windows:
            QMessageBox.information(self, "Naming Rules Open", "Please close Naming Rules before changing Project.")
            self.refresh_project_combo()
            return
        self.save_current_project_data()
        self.current_project = project_name
        self.project_data = ensure_default_naming_data(load_project(self.current_client, project_name))
        self.folder_sets = self.project_data.get("repositories", {})
        self.saved_searches = self.folder_sets
        self.search_locations = []
        self.refresh_folder_set_combo()
        self.refresh_saved_search_combo()
        self.refresh_location_list()
        self.settings["last_project"] = self.current_project
        save_settings(self.settings)
        self.update_window_context_title()
        self.status.showMessage(f"Project loaded: {self.current_project}")

    def save_current_client_data(self):
        self.current_client = self.client_combo.currentText().strip() if hasattr(self, "client_combo") and self.client_combo.currentText().strip() else self.current_client
        self.client_data = load_client(self.current_client)
        save_client(self.current_client, self.client_data)
        self.settings["last_client"] = self.current_client
        save_settings(self.settings)
        self.status.showMessage(f"Client saved: {self.current_client}")

    def save_current_project_data(self):
        if not hasattr(self, "current_project"):
            return
        if hasattr(self, "project_combo") and self.project_combo.currentText().strip():
            self.current_project = self.project_combo.currentText().strip()
        if hasattr(self, "client_combo") and self.client_combo.currentText().strip():
            self.current_client = self.client_combo.currentText().strip()
        self.project_data["repositories"] = self.folder_sets
        self.project_data.setdefault("project_info", {})
        self.project_data["project_info"]["client"] = self.current_client
        self.project_data["project_info"]["name"] = self.current_project
        save_project(self.current_client, self.current_project, self.project_data)
        self.settings["last_client"] = self.current_client
        self.settings["last_project"] = self.current_project
        self.settings["last_folder_set"] = self.folder_set_combo.currentText() if hasattr(self, "folder_set_combo") else ""
        self.settings["last_saved_search"] = self.saved_search_combo.currentText() if hasattr(self, "saved_search_combo") else ""
        save_settings(self.settings)
        self.project_dirty = False
        self.repository_dirty = False
        self.update_window_context_title()
        self.status.showMessage(f"Project saved: {self.current_project}")

    def new_client(self):
        name, ok = QInputDialog.getText(self, "New Client", "Enter client name:")
        if not ok or not name.strip():
            return
        name = name.strip()
        create_client(name)
        self.current_client = name
        self.current_project = "Default Project"
        self.client_data = load_client(name)
        self.project_data = ensure_default_naming_data(load_project(name, self.current_project))
        self.folder_sets = self.project_data.get("repositories", {})
        self.saved_searches = self.folder_sets
        self.search_locations = []
        self.refresh_client_combo()
        self.refresh_client_combo()
        self.refresh_project_combo()
        self.refresh_folder_set_combo()
        self.refresh_saved_search_combo()
        self.refresh_location_list()
        self.save_current_project_data()

    def rename_current_client(self):
        current = self.client_combo.currentText().strip()
        new, ok = QInputDialog.getText(self, "Rename Client", "Client name:", text=current)
        if not ok or not new.strip():
            return
        new = new.strip()
        if new != current and new in list_clients():
            QMessageBox.warning(self, "Duplicate Client", f"A client named '{new}' already exists.")
            return
        self.save_current_project_data()
        try:
            rename_client(current, new)
        except Exception as exc:
            QMessageBox.warning(self, "Rename Client Failed", str(exc))
            return
        self.current_client = new
        self.refresh_client_combo()
        self.refresh_project_combo()
        self.save_current_project_data()

    def delete_current_client(self):
        name = self.client_combo.currentText().strip()
        if not name or name == "Default Client":
            QMessageBox.information(self, "Delete Client", "Default Client cannot be deleted.")
            return
        if QMessageBox.question(self, "Delete Client", f"Delete client '{name}' and all projects?") == QMessageBox.Yes:
            delete_client(name)
            self.current_client = "Default Client"
            self.current_project = "Default Project"
            self.refresh_client_combo()
            self.refresh_project_combo()
            self.project_data = ensure_default_naming_data(load_project(self.current_client, self.current_project))
            self.folder_sets = self.project_data.get("repositories", {})
            self.saved_searches = self.folder_sets
            self.refresh_folder_set_combo()
            self.refresh_saved_search_combo()
            self.refresh_location_list()
            self.save_current_project_data()

    def new_project(self):
        name, ok = QInputDialog.getText(self, "New Project", "Enter project name:")
        if not ok or not name.strip():
            return
        name = name.strip()
        create_project(self.current_client, name)
        self.current_project = name
        self.project_data = ensure_default_naming_data(load_project(self.current_client, name))
        self.folder_sets = self.project_data.get("repositories", {})
        self.saved_searches = self.folder_sets
        self.search_locations = []
        self.refresh_client_combo()
        self.refresh_project_combo()
        self.refresh_folder_set_combo()
        self.refresh_saved_search_combo()
        self.refresh_location_list()
        self.save_current_project_data()

    def rename_current_project(self):
        current = self.project_combo.currentText().strip()
        new, ok = QInputDialog.getText(self, "Rename Project", "Project name:", text=current)
        if not ok or not new.strip():
            return
        new = new.strip()
        if new != current and new in list_projects(self.current_client):
            QMessageBox.warning(self, "Duplicate Project", f"A project named '{new}' already exists.")
            return
        self.save_current_project_data()
        try:
            rename_project(self.current_client, current, new)
        except Exception as exc:
            QMessageBox.warning(self, "Rename Project Failed", str(exc))
            return
        self.current_project = new
        self.project_data = ensure_default_naming_data(load_project(self.current_client, new))
        self.folder_sets = self.project_data.get("repositories", {})
        self.saved_searches = self.folder_sets
        self.refresh_client_combo()
        self.refresh_project_combo()
        self.refresh_folder_set_combo()
        self.refresh_saved_search_combo()
        self.refresh_location_list()
        self.save_current_project_data()

    def delete_current_project(self):
        name = self.project_combo.currentText().strip()
        if not name or name == "Default Project":
            QMessageBox.information(self, "Delete Project", "Default Project cannot be deleted.")
            return
        if QMessageBox.question(self, "Delete Project", f"Delete project '{name}'?") == QMessageBox.Yes:
            delete_project(self.current_client, name)
            self.refresh_project_combo()
            self.current_project = self.project_combo.currentText() or "Default Project"
            self.project_data = ensure_default_naming_data(load_project(self.current_client, self.current_project))
            self.folder_sets = self.project_data.get("repositories", {})
            self.saved_searches = self.folder_sets
            self.refresh_folder_set_combo()
            self.refresh_saved_search_combo()
            self.refresh_location_list()
            self.save_current_project_data()


    # ---------- Extension / Preset Selection ----------

    def mark_custom_preset(self):
        if self.loading_settings:
            return
        self.file_type_preset.blockSignals(True)
        self.file_type_preset.setCurrentText("Custom")
        self.file_type_preset.blockSignals(False)

    def on_preset_changed(self, preset_name):
        self.apply_preset_by_name(preset_name)
        if not self.loading_settings:
            self.status.showMessage(f"Applied preset: {preset_name}")

    def apply_preset_by_name(self, preset_name):
        labels = get_preset_labels(
            preset_name,
            presets=self.presets,
            all_labels=list(self.flattened_extensions.keys())
        )

        for label, cb in self.extension_checks.items():
            cb.blockSignals(True)
            cb.setChecked(label in labels)
            cb.blockSignals(False)

    def select_all_extensions(self):
        for cb in self.extension_checks.values():
            cb.blockSignals(True)
            cb.setChecked(True)
            cb.blockSignals(False)

        self.file_type_preset.blockSignals(True)
        self.file_type_preset.setCurrentText("Everything")
        self.file_type_preset.blockSignals(False)
        self.status.showMessage("All extensions selected.")

    def select_no_extensions(self):
        for cb in self.extension_checks.values():
            cb.blockSignals(True)
            cb.setChecked(False)
            cb.blockSignals(False)

        self.file_type_preset.blockSignals(True)
        self.file_type_preset.setCurrentText("None")
        self.file_type_preset.blockSignals(False)
        self.status.showMessage("No extensions selected.")

    def invert_extensions(self):
        for cb in self.extension_checks.values():
            cb.blockSignals(True)
            cb.setChecked(not cb.isChecked())
            cb.blockSignals(False)

        self.file_type_preset.blockSignals(True)
        self.file_type_preset.setCurrentText("Custom")
        self.file_type_preset.blockSignals(False)
        self.status.showMessage("Extension selection inverted.")

    def get_selected_labels(self):
        return [label for label, cb in self.extension_checks.items() if cb.isChecked()]

    def get_current_filter_settings(self):
        return {
            "preset": self.file_type_preset.currentText(),
            "selected_extensions": self.get_selected_labels(),
            "custom_extensions": self.custom_extensions.text().strip()
        }

    def apply_filter_settings(self, filters):
        selected_labels = filters.get("selected_extensions", [])

        for label, cb in self.extension_checks.items():
            cb.blockSignals(True)
            cb.setChecked(label in selected_labels)
            cb.blockSignals(False)

        self.custom_extensions.setText(filters.get("custom_extensions", ""))

        preset = filters.get("preset", "None")
        if preset in self.presets:
            self.file_type_preset.blockSignals(True)
            self.file_type_preset.setCurrentText(preset)
            self.file_type_preset.blockSignals(False)

            if not selected_labels:
                self.apply_preset_by_name(preset)

    # ---------- Settings ----------

    def _load_settings_to_ui(self):
        self.loading_settings = True

        # Load Project list first so saved projects appear after reopening the app.
        if hasattr(self, "project_combo"):
            self.refresh_project_combo()

        self.refresh_folder_set_combo()
        self.refresh_saved_search_combo()
        self.refresh_location_list()

        last_set = self.settings.get("last_folder_set", "")
        if last_set:
            idx = self.folder_set_combo.findText(last_set)
            if idx >= 0:
                self.folder_set_combo.setCurrentIndex(idx)

        last_search = self.settings.get("last_saved_search", "")
        if last_search:
            idx = self.saved_search_combo.findText(last_search)
            if idx >= 0:
                self.saved_search_combo.setCurrentIndex(idx)

        self.apply_filter_settings(self.settings.get("filters", {}))

        self.loading_settings = False

    def save_current_settings(self):
        self.save_current_project_data()

        self.settings["search_locations"] = self.search_locations
        self.settings["last_project"] = self.current_project
        self.settings["last_folder_set"] = self.folder_set_combo.currentText()
        self.settings["last_saved_search"] = self.saved_search_combo.currentText()
        self.settings["filters"] = self.get_current_filter_settings()
        save_settings(self.settings)
        self.status.showMessage("Settings saved.")

    # ---------- Repositorys ----------


    def on_repository_changed(self, repository_name):
        if self.loading_settings or not repository_name:
            return

        if repository_name not in self.folder_sets:
            return

        # Repository dropdown auto-loads the selected repository.
        data = self.folder_sets[repository_name]
        self.search_locations = list(data.get("locations", []))
        self.apply_filter_settings(data.get("filters", {}))
        self.refresh_location_list()

        self.settings["last_folder_set"] = repository_name
        save_settings(self.settings)
        self.update_window_context_title()
        self.status.showMessage(f"Repository loaded: {repository_name}")

    def save_current_repository(self):
        name = self.folder_set_combo.currentText().strip()

        if not name:
            self.new_repository()
            return

        if not self.search_locations:
            QMessageBox.warning(self, "No Folders", "Please add at least one folder first.")
            return

        self.folder_sets[name] = {
            "locations": list(self.search_locations),
            "filters": self.get_current_filter_settings()
        }

        self.repository_dirty = False
        self.project_dirty = True
        self.save_current_project_data()
        self.save_current_settings()
        self.status.showMessage(f"Repository saved: {name}")

    def rename_current_repository(self):
        current_name = self.folder_set_combo.currentText().strip()
        if not current_name:
            QMessageBox.information(self, "Rename Repository", "Please select a repository first.")
            return

        new_name, ok = QInputDialog.getText(
            self,
            "Rename Repository",
            "Repository name:",
            text=current_name
        )

        if not ok:
            return

        new_name = new_name.strip()
        if not new_name:
            return

        if new_name != current_name and new_name in self.folder_sets:
            QMessageBox.warning(self, "Duplicate Repository", f"A repository named '{new_name}' already exists.")
            return

        data = self.folder_sets.get(current_name, {
            "locations": list(self.search_locations),
            "filters": self.get_current_filter_settings()
        })

        data["locations"] = list(self.search_locations)
        data["filters"] = self.get_current_filter_settings()

        if new_name != current_name and current_name in self.folder_sets:
            del self.folder_sets[current_name]

        self.folder_sets[new_name] = data

        self.refresh_folder_set_combo()
        self.folder_set_combo.setCurrentText(new_name)

        self.repository_dirty = False
        self.project_dirty = True
        self.save_current_project_data()
        self.save_current_settings()
        self.status.showMessage(f"Repository renamed: {new_name}")


    def refresh_folder_set_combo(self):
        current = self.folder_set_combo.currentText()
        self.folder_set_combo.blockSignals(True)
        self.folder_set_combo.clear()
        self.folder_set_combo.addItems(sorted(self.folder_sets.keys()))
        if current:
            idx = self.folder_set_combo.findText(current)
            if idx >= 0:
                self.folder_set_combo.setCurrentIndex(idx)
        self.folder_set_combo.blockSignals(False)

    def refresh_location_list(self):
        self.location_list.clear()
        for folder in self.search_locations:
            self.location_list.addItem(folder)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Search Folder")
        if folder and folder not in self.search_locations:
            self.search_locations.append(folder)
            self.repository_dirty = True
            self.project_dirty = True
            self.refresh_location_list()

    def remove_selected_folder(self):
        row = self.location_list.currentRow()
        if row >= 0:
            self.search_locations.pop(row)
            self.repository_dirty = True
            self.project_dirty = True
            self.refresh_location_list()

    def clear_locations(self):
        self.search_locations = []
        self.repository_dirty = True
        self.project_dirty = True
        self.refresh_location_list()

    def get_next_folder_set_name(self):
        index = 1
        while True:
            name = f"Repository{index:03d}"
            if name not in self.folder_sets:
                return name
            index += 1

    def new_repository(self):
        default_name = self.get_next_folder_set_name()
        name, ok = QInputDialog.getText(
            self,
            "New Repository",
            "Enter repository name:",
            text=default_name
        )

        if not ok:
            return

        name = name.strip() or default_name

        if name in self.folder_sets:
            QMessageBox.warning(self, "Duplicate Repository", f"A repository named '{name}' already exists.")
            return

        self.folder_sets[name] = {
            "locations": list(self.search_locations),
            "filters": self.get_current_filter_settings()
        }

        self.refresh_folder_set_combo()
        self.folder_set_combo.setCurrentText(name)
        self.repository_dirty = True
        self.project_dirty = True
        self.save_current_settings()
        self.status.showMessage(f"Repository created: {name}")


    def save_current_as_folder_set(self):
        if not self.search_locations:
            QMessageBox.warning(self, "No Folders", "Please add at least one folder first.")
            return

        default_name = self.get_next_folder_set_name()
        name, ok = QInputDialog.getText(self, "Save Repository", "Enter repository name:", text=default_name)

        if not ok:
            return

        name = name.strip() or default_name

        if name in self.folder_sets:
            QMessageBox.warning(self, "Duplicate Repository", f"A repository named '{name}' already exists. Use Update Set to modify it.")
            return

        self.folder_sets[name] = {
            "locations": list(self.search_locations),
            "filters": self.get_current_filter_settings()
        }

        self.refresh_folder_set_combo()
        self.folder_set_combo.setCurrentText(name)
        self.save_current_settings()
        self.repository_dirty = False
        self.project_dirty = False
        self.status.showMessage(f"Repository saved: {name}")

    def update_current_folder_set(self):
        if not self.search_locations:
            QMessageBox.warning(self, "No Folders", "Please add at least one folder first.")
            return

        current_name = self.folder_set_combo.currentText().strip() or self.get_next_folder_set_name()
        new_name, ok = QInputDialog.getText(self, "Update Repository", "Repository name:", text=current_name)

        if not ok:
            return

        new_name = new_name.strip() or self.get_next_folder_set_name()

        if new_name != current_name and new_name in self.folder_sets:
            QMessageBox.warning(self, "Duplicate Repository", f"A repository named '{new_name}' already exists.")
            return

        if current_name in self.folder_sets and new_name != current_name:
            del self.folder_sets[current_name]

        self.folder_sets[new_name] = {
            "locations": list(self.search_locations),
            "filters": self.get_current_filter_settings()
        }

        self.refresh_folder_set_combo()
        self.folder_set_combo.setCurrentText(new_name)
        self.save_current_settings()
        self.repository_dirty = False
        self.project_dirty = False
        self.status.showMessage(f"Repository updated: {new_name}")

    def load_selected_folder_set(self):
        name = self.folder_set_combo.currentText()
        if not name or name not in self.folder_sets:
            QMessageBox.information(self, "Repository", "Please select a valid repository.")
            return

        data = self.folder_sets[name]
        self.search_locations = list(data.get("locations", []))
        self.apply_filter_settings(data.get("filters", {}))

        self.refresh_location_list()
        self.save_current_settings()
        self.status.showMessage(f"Repository loaded: {name}")

    def delete_selected_folder_set(self):
        name = self.folder_set_combo.currentText()
        if not name or name not in self.folder_sets:
            return

        if QMessageBox.question(self, "Delete Repository", f"Delete repository '{name}'?") == QMessageBox.Yes:
            del self.folder_sets[name]
            self.refresh_folder_set_combo()
            self.save_current_settings()
            self.status.showMessage(f"Repository deleted: {name}")

    # ---------- Saved Searches ----------


    def on_saved_search_changed(self, saved_search_name):
        if self.loading_settings or not saved_search_name:
            return

        if saved_search_name not in self.saved_searches:
            return

        data = self.saved_searches[saved_search_name]
        self.apply_filter_settings(data.get("filters", {}))

        self.settings["last_saved_search"] = saved_search_name
        save_settings(self.settings)
        self.update_window_context_title()
        self.status.showMessage(f"Saved search loaded: {saved_search_name}")

    def new_saved_search(self):
        default_name = self.get_next_saved_search_name()
        name, ok = QInputDialog.getText(
            self,
            "New Saved Search",
            "Enter saved search name:",
            text=default_name
        )

        if not ok:
            return

        name = name.strip() or default_name

        if name in self.saved_searches:
            QMessageBox.warning(self, "Duplicate Saved Search", f"A saved search named '{name}' already exists.")
            return

        self.saved_searches[name] = {
            "filters": self.get_current_filter_settings()
        }

        self.refresh_saved_search_combo()
        self.saved_search_combo.setCurrentText(name)
        self.project_dirty = True
        self.save_current_project_data()
        self.save_current_settings()
        self.status.showMessage(f"Saved search created: {name}")

    def save_current_saved_search(self):
        name = self.saved_search_combo.currentText().strip()

        if not name:
            self.new_saved_search()
            return

        self.saved_searches[name] = {
            "filters": self.get_current_filter_settings()
        }

        self.project_dirty = True
        self.save_current_project_data()
        self.save_current_settings()
        self.status.showMessage(f"Saved search saved: {name}")

    def rename_current_saved_search(self):
        current_name = self.saved_search_combo.currentText().strip()
        if not current_name:
            QMessageBox.information(self, "Rename Saved Search", "Please select a saved search first.")
            return

        new_name, ok = QInputDialog.getText(
            self,
            "Rename Saved Search",
            "Saved search name:",
            text=current_name
        )

        if not ok:
            return

        new_name = new_name.strip()
        if not new_name:
            return

        if new_name != current_name and new_name in self.saved_searches:
            QMessageBox.warning(self, "Duplicate Saved Search", f"A saved search named '{new_name}' already exists.")
            return

        data = self.saved_searches.get(current_name, {"filters": self.get_current_filter_settings()})
        data["filters"] = self.get_current_filter_settings()

        if new_name != current_name and current_name in self.saved_searches:
            del self.saved_searches[current_name]

        self.saved_searches[new_name] = data

        self.refresh_saved_search_combo()
        self.saved_search_combo.setCurrentText(new_name)
        self.project_dirty = True
        self.save_current_project_data()
        self.save_current_settings()
        self.status.showMessage(f"Saved search renamed: {new_name}")

    def ensure_default_saved_search_exists(self):
        if self.saved_searches:
            return

        default_name = "Default Search"
        self.saved_searches[default_name] = {
            "filters": self.get_current_filter_settings()
        }

        self.refresh_saved_search_combo()
        self.saved_search_combo.setCurrentText(default_name)
        self.project_dirty = True
        self.save_current_project_data()
        self.save_current_settings()
        self.status.showMessage("Default saved search created automatically.")


    def refresh_saved_search_combo(self):
        current = self.saved_search_combo.currentText()
        self.saved_search_combo.blockSignals(True)
        self.saved_search_combo.clear()
        self.saved_search_combo.addItems(sorted(self.saved_searches.keys()))
        if current:
            idx = self.saved_search_combo.findText(current)
            if idx >= 0:
                self.saved_search_combo.setCurrentIndex(idx)
        self.saved_search_combo.blockSignals(False)

    def get_next_saved_search_name(self):
        index = 1
        while True:
            name = f"SavedSearch{index:03d}"
            if name not in self.saved_searches:
                return name
            index += 1

    def save_current_as_saved_search(self):
        default_name = self.get_next_saved_search_name()
        name, ok = QInputDialog.getText(self, "Save Search", "Enter saved search name:", text=default_name)

        if not ok:
            return

        name = name.strip() or default_name

        if name in self.saved_searches:
            QMessageBox.warning(self, "Duplicate Saved Search", f"A saved search named '{name}' already exists. Use Update Search to modify it.")
            return

        self.saved_searches[name] = {"filters": self.get_current_filter_settings()}

        self.refresh_saved_search_combo()
        self.saved_search_combo.setCurrentText(name)
        self.save_current_settings()
        self.project_dirty = False
        self.status.showMessage(f"Saved search created: {name}")

    def legacy_update_current_saved_search(self):
        current_name = self.saved_search_combo.currentText().strip() or self.get_next_saved_search_name()
        new_name, ok = QInputDialog.getText(self, "Update Saved Search", "Saved search name:", text=current_name)

        if not ok:
            return

        new_name = new_name.strip() or self.get_next_saved_search_name()

        if new_name != current_name and new_name in self.saved_searches:
            QMessageBox.warning(self, "Duplicate Saved Search", f"A saved search named '{new_name}' already exists.")
            return

        if current_name in self.saved_searches and new_name != current_name:
            del self.saved_searches[current_name]

        self.saved_searches[new_name] = {"filters": self.get_current_filter_settings()}

        self.refresh_saved_search_combo()
        self.saved_search_combo.setCurrentText(new_name)
        self.save_current_settings()
        self.project_dirty = False
        self.status.showMessage(f"Saved search updated: {new_name}")

    def load_selected_saved_search(self):
        name = self.saved_search_combo.currentText()
        if not name or name not in self.saved_searches:
            QMessageBox.information(self, "Saved Search", "Please select a valid saved search.")
            return

        data = self.saved_searches[name]
        self.apply_filter_settings(data.get("filters", {}))
        self.save_current_settings()
        self.status.showMessage(f"Saved search loaded: {name}")

    def delete_selected_saved_search(self):
        name = self.saved_search_combo.currentText()
        if not name or name not in self.saved_searches:
            return

        if QMessageBox.question(self, "Delete Saved Search", f"Delete saved search '{name}'?") == QMessageBox.Yes:
            del self.saved_searches[name]
            self.refresh_saved_search_combo()
            self.save_current_settings()
            self.status.showMessage(f"Saved search deleted: {name}")

    # ---------- Scanning ----------

    def selected_extensions(self):
        return get_selected_extensions(
            self.get_selected_labels(),
            self.custom_extensions.text(),
            extension_definitions=self.extension_definitions
        )

    def start_scan(self):
        if self.scan_thread and self.scan_thread.is_alive():
            self.status.showMessage("Scan already running.")
            return

        if not self.search_locations:
            QMessageBox.warning(self, "No Search Locations", "Please add or load at least one search location.")
            return

        # First scan in a project: automatically save current filters as Default Search.
        self.ensure_default_saved_search_exists()

        selected_exts = self.selected_extensions()
        if not selected_exts:
            QMessageBox.warning(self, "No Extensions", "Please select at least one extension or enter custom extensions.")
            return

        folder_set_name = self.folder_set_combo.currentText().strip() or "Manual Repository"
        saved_search_name = self.saved_search_combo.currentText().strip() or self.file_type_preset.currentText().strip() or "Manual Search"
        tab_name = f"{folder_set_name} - {saved_search_name}"

        table = self.create_results_tab(tab_name)
        try:
            container = table.parent()
            container.scan_start_time = time.time()
            container.status_label.setText("Status: Scanning")
        except Exception:
            pass
        self.stop_scan = False

        signals = ScanSignals()
        signals.row_found.connect(lambda row: self.add_result_row(table, row))
        signals.status.connect(self.status.showMessage)
        signals.finished.connect(lambda name, count: self.finish_scan_tab(table, name, count, "Complete"))

        locations = list(self.search_locations)

        def worker():
            count = 0
            try:
                for row in scan_locations(
                    locations,
                    selected_exts,
                    stop_callback=lambda: self.stop_scan,
                    progress_callback=lambda c: signals.status.emit(f"Scanning '{tab_name}'... {c} files found.")
                ):
                    if self.stop_scan:
                        break
                    count += 1
                    signals.row_found.emit(row)

                if self.stop_scan:
                    signals.status.emit(f"Scan stopped in '{tab_name}'. {count:,} files found.")
                    self.finish_scan_tab(table, tab_name, count, "Stopped")
                else:
                    signals.finished.emit(tab_name, count)
            except Exception as exc:
                signals.status.emit(f"Scan failed: {exc}")

        self.scan_thread = threading.Thread(target=worker, daemon=True)
        self.scan_thread.start()
        self.status.showMessage(f"Scanning '{tab_name}'...")

    def format_elapsed(self, seconds):
        seconds = int(max(seconds, 0))
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def update_tab_dashboard_live(self, table, full_path, size_mb, status_text="Scanning"):
        container = table.parent()
        if not hasattr(container, "count_label"):
            return

        try:
            container.total_size_mb += float(size_mb or 0)
        except Exception:
            pass

        folder = os.path.dirname(full_path) if full_path else ""
        if folder:
            container.unique_folders.add(folder)

        elapsed = time.time() - getattr(container, "scan_start_time", time.time())
        count = table.rowCount()
        speed = count / elapsed if elapsed > 0 else 0

        container.scan_status = status_text
        container.status_label.setText(f"Status: {status_text}")
        container.count_label.setText(f"Files: {count:,}")
        container.folders_label.setText(f"Folders: {len(container.unique_folders):,}")
        container.size_label.setText(f"Total Size: {container.total_size_mb:,.2f} MB")
        container.elapsed_label.setText(f"Elapsed: {self.format_elapsed(elapsed)}")
        container.speed_label.setText(f"Speed: {speed:,.1f} files/sec")
        container.current_folder_label.setText(f"Current Folder: {folder or '-'}")

        tab_index = self.tabs.indexOf(container)
        if tab_index >= 0:
            base_name = self.tabs.tabText(tab_index).split("  |  ")[0]
            self.tabs.setTabText(tab_index, f"{base_name}  |  {count:,}")


    def collect_snapshot_rows(self, table):
        rows = []
        for row in range(table.rowCount()):
            def cell(col):
                item = table.item(row, col)
                return item.text() if item else ""

            rows.append(
                {
                    "file_name": cell(0),
                    "extension": cell(1),
                    "folder_path": cell(2),
                    "size_mb": cell(3),
                    "type": cell(4),
                    "date_modified": cell(5),
                    "date_created": cell(6),
                    "attributes": cell(7),
                    "full_path": cell(8),
                }
            )
        return rows

    def finish_scan_tab(self, table, name, count, status_text="Complete"):
        container = table.parent()
        if hasattr(container, "count_label"):
            elapsed = time.time() - getattr(container, "scan_start_time", time.time())
            speed = count / elapsed if elapsed > 0 else 0

            container.status_label.setText(f"Status: {status_text}")
            container.count_label.setText(f"Files: {count:,}")
            container.folders_label.setText(f"Folders: {len(getattr(container, 'unique_folders', [])):,}")
            container.size_label.setText(f"Total Size: {getattr(container, 'total_size_mb', 0):,.2f} MB")
            container.elapsed_label.setText(f"Elapsed: {self.format_elapsed(elapsed)}")
            container.speed_label.setText(f"Avg Speed: {speed:,.1f} files/sec")
            container.current_folder_label.setText("Current Folder: -")

            tab_index = self.tabs.indexOf(container)
            if tab_index >= 0:
                base_name = self.tabs.tabText(tab_index).split("  |  ")[0]
                icon = "✓" if status_text == "Complete" else "■"
                self.tabs.setTabText(tab_index, f"{icon} {base_name}  |  {count:,}")

        if status_text == "Complete":
            try:
                folder_set_name = self.folder_set_combo.currentText().strip() or "Manual Repository"
                saved_search_name = self.saved_search_combo.currentText().strip() or self.file_type_preset.currentText().strip() or "Manual Search"
                container = table.parent()
                file_rows = self.collect_snapshot_rows(table)
                changed, snapshot = save_snapshot_if_changed(
                    folder_set_name=folder_set_name,
                    saved_search_name=saved_search_name,
                    file_rows=file_rows,
                    total_size_mb=getattr(container, "total_size_mb", 0),
                    folders_count=len(getattr(container, "unique_folders", [])),
                    project_name=getattr(self, "current_project", ""),
                    client_name=getattr(self, "current_client", ""),
                )

                if hasattr(container, "status_label"):
                    if changed:
                        container.status_label.setText("Status: Complete - New Snapshot Saved")
                    else:
                        container.status_label.setText("Status: Complete - No Changes")

                if hasattr(container, "current_folder_label"):
                    if changed:
                        container.current_folder_label.setText(
                            f"Snapshot: New snapshot saved at {snapshot.get('created_at', '')}"
                        )
                    else:
                        container.current_folder_label.setText(
                            f"Snapshot: No changes detected. Last checked updated at {snapshot.get('created_at', '')}"
                        )

                snapshot_msg = "new snapshot saved" if changed else "no changes; snapshot not duplicated"
                self.status.showMessage(
                    f"Scan complete in '{name}'. {count:,} files found — {snapshot_msg}."
                )
                return
            except Exception as exc:
                self.status.showMessage(
                    f"Scan complete in '{name}'. {count:,} files found. Snapshot check failed: {exc}"
                )
                return

        self.status.showMessage(f"Scan {status_text.lower()} in '{name}'. {count:,} files found.")

    def stop_scan_now(self):
        self.stop_scan = True
        self.status.showMessage("Stopping scan... please wait.")

    # ---------- Results Grid ----------

    def create_results_tab(self, name):
        safe_name = name[:60] if name else "Manual Search"

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        dashboard = QFrame()
        dashboard.setFrameShape(QFrame.StyledPanel)
        dashboard.setStyleSheet("QFrame { background-color: #f7fbff; border: 1px solid #c8d9ee; border-radius: 4px; } QLabel { font-size: 9pt; }")
        dashboard_layout = QGridLayout(dashboard)
        dashboard_layout.setContentsMargins(8, 4, 8, 4)
        dashboard_layout.setHorizontalSpacing(18)
        dashboard_layout.setVerticalSpacing(2)

        status_label = QLabel("Status: Ready")
        count_label = QLabel("Files: 0")
        folders_label = QLabel("Folders: 0")
        size_label = QLabel("Total Size: 0 MB")
        elapsed_label = QLabel("Elapsed: 00:00:00")
        speed_label = QLabel("Speed: 0 files/sec")
        current_folder_label = QLabel("Current Folder: -")
        current_folder_label.setMinimumWidth(400)

        dashboard_layout.addWidget(status_label, 0, 0)
        dashboard_layout.addWidget(count_label, 0, 1)
        dashboard_layout.addWidget(folders_label, 0, 2)
        dashboard_layout.addWidget(size_label, 0, 3)
        dashboard_layout.addWidget(elapsed_label, 0, 4)
        dashboard_layout.addWidget(speed_label, 0, 5)
        dashboard_layout.addWidget(current_folder_label, 1, 0, 1, 6)

        layout.addWidget(dashboard)

        table = QTableWidget()
        table.setColumnCount(len(COLUMNS))
        table.setHorizontalHeaderLabels(COLUMNS)
        table.verticalHeader().hide()
        table.setAlternatingRowColors(True)
        table.setSortingEnabled(True)
        table.setSelectionBehavior(QTableWidget.SelectRows)
        table.setSelectionMode(QTableWidget.SingleSelection)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        table.horizontalHeader().setStretchLastSection(False)
        table.cellClicked.connect(lambda r, c, t=table: self.on_grid_cell_clicked(t, r, c))
        table.cellDoubleClicked.connect(lambda r, c, t=table: self.on_grid_cell_clicked(t, r, c))

        table.setColumnWidth(0, 210)
        table.setColumnWidth(1, 110)
        table.setColumnWidth(2, 420)
        table.setColumnWidth(3, 100)
        table.setColumnWidth(4, 130)
        table.setColumnWidth(5, 160)
        table.setColumnWidth(6, 160)
        table.setColumnWidth(7, 90)
        table.setColumnHidden(8, True)

        # Metadata columns from Naming Rules
        for col in range(9, len(COLUMNS)):
            table.setColumnWidth(col, 150)

        filter_table = QTableWidget()
        filter_table.setColumnCount(len(COLUMNS))
        filter_table.setRowCount(1)
        filter_table.setHorizontalHeaderLabels([""] * len(COLUMNS))
        filter_table.verticalHeader().hide()
        filter_table.horizontalHeader().hide()
        filter_table.setShowGrid(False)
        filter_table.setFrameShape(QFrame.NoFrame)
        filter_table.setFixedHeight(34)
        filter_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        filter_table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        for col in range(len(COLUMNS)):
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItem("")
            combo.setToolTip("Type text to filter, or select one of the top distinct values")
            combo.lineEdit().setPlaceholderText("Contains / select...")
            combo.currentTextChanged.connect(lambda text, t=table, f=filter_table: self.apply_grid_filter_for_table(t, f))
            filter_table.setCellWidget(0, col, combo)
            filter_table.setColumnWidth(col, table.columnWidth(col))
            filter_table.setColumnHidden(col, table.isColumnHidden(col))

        def sync_filter_widths(logical_index, old_size, new_size):
            filter_table.setColumnWidth(logical_index, new_size)

        table.horizontalHeader().sectionResized.connect(sync_filter_widths)

        # Keep filter row and result grid perfectly aligned during horizontal scrolling.
        table.horizontalScrollBar().valueChanged.connect(filter_table.horizontalScrollBar().setValue)
        filter_table.horizontalScrollBar().valueChanged.connect(table.horizontalScrollBar().setValue)

        # Final alignment pass after widths/hidden columns are configured.
        for col in range(len(COLUMNS)):
            filter_table.setColumnWidth(col, table.columnWidth(col))
            filter_table.setColumnHidden(col, table.isColumnHidden(col))

        layout.addWidget(filter_table)
        layout.addWidget(table, stretch=1)

        self.tabs.addTab(container, safe_name)
        self.tabs.setCurrentWidget(container)

        container.result_table = table
        container.filter_table = filter_table
        container.scan_dashboard = dashboard
        container.status_label = status_label
        container.count_label = count_label
        container.folders_label = folders_label
        container.size_label = size_label
        container.elapsed_label = elapsed_label
        container.speed_label = speed_label
        container.current_folder_label = current_folder_label
        container.scan_start_time = time.time()
        container.total_size_mb = 0.0
        container.unique_folders = set()
        container.scan_status = "Ready"

        return table

    def add_result_row(self, table, row_data):
        # scan_locations returns: search_location, full_path, file_name, label, ext, size_mb, modified
        search_location, full_path, file_name, label, ext, size_mb, modified = row_data

        folder_path = os.path.dirname(full_path)
        try:
            created = datetime.fromtimestamp(os.path.getctime(full_path)).strftime("%Y-%m-%d %H:%M")
        except Exception:
            created = ""

        try:
            attributes = "A"
            if os.path.exists(full_path) and not os.access(full_path, os.W_OK):
                attributes += ", R"
        except Exception:
            attributes = ""

        metadata = match_file(file_name, full_path, self.project_data)

        display = [
            file_name,
            ext,
            folder_path,
            str(size_mb),
            f"{label} File" if label else "File",
            modified,
            created,
            attributes,
            full_path,
        ] + [metadata.get(col, "") for col in METADATA_COLUMNS]

        sorting = table.isSortingEnabled()
        table.setSortingEnabled(False)

        row = table.rowCount()
        table.insertRow(row)

        for col, value in enumerate(display):
            item = QTableWidgetItem(str(value))
            if col == 3:
                try:
                    item.setData(Qt.EditRole, float(value))
                except Exception:
                    pass
            table.setItem(row, col, item)

        table.setSortingEnabled(sorting)

        self.update_tab_dashboard_live(table, full_path, size_mb, "Scanning")

        container = table.parent()
        if hasattr(container, "filter_table"):
            self.update_filter_dropdown_values(table, container.filter_table)
            self.apply_grid_filter_for_table(table, container.filter_table)

    def update_filter_dropdown_values(self, table, filter_table, max_values=10):
        for col in range(table.columnCount()):
            combo = filter_table.cellWidget(0, col)
            if not combo:
                continue

            current_text = combo.currentText()

            values = {}
            for row in range(table.rowCount()):
                item = table.item(row, col)
                if not item:
                    continue

                text = item.text().strip()
                if not text:
                    continue

                values[text] = values.get(text, 0) + 1

            # Sort by most common first, then alphabetically.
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


    def apply_grid_filter_for_table(self, table, filter_table):
        filters = []
        for col in range(table.columnCount()):
            widget = filter_table.cellWidget(0, col)
            filters.append(widget.currentText().strip().lower() if widget else "")

        if not any(filters):
            for row in range(table.rowCount()):
                table.setRowHidden(row, False)
            return

        for row in range(table.rowCount()):
            show_row = True
            for col, filter_text in enumerate(filters):
                if not filter_text:
                    continue

                item = table.item(row, col)
                cell_text = item.text().lower() if item else ""

                terms = [term for term in filter_text.split() if term]
                if not all(term in cell_text for term in terms):
                    show_row = False
                    break

            table.setRowHidden(row, not show_row)

    def apply_active_grid_filter(self):
        table = self.get_active_table()
        container = self.tabs.currentWidget()
        if table and hasattr(container, "filter_table"):
            self.apply_grid_filter_for_table(table, container.filter_table)

    def clear_active_grid_filter(self):
        container = self.tabs.currentWidget()
        table = self.get_active_table()
        if not table or not hasattr(container, "filter_table"):
            return

        filter_table = container.filter_table
        for col in range(filter_table.columnCount()):
            widget = filter_table.cellWidget(0, col)
            if widget:
                widget.blockSignals(True)
                widget.setCurrentText("")
                widget.blockSignals(False)

        self.apply_grid_filter_for_table(table, filter_table)
        self.status.showMessage("Grid filters cleared.")

    def get_active_table(self):
        widget = self.tabs.currentWidget()
        if widget and hasattr(widget, "result_table"):
            return widget.result_table
        return None

    def close_tab(self, index):
        self.tabs.removeTab(index)

    def on_grid_cell_clicked(self, table, row, col):
        item = table.item(row, col)
        if item:
            value = item.text()
            QApplication.clipboard().setText(value)
            header = table.horizontalHeaderItem(col).text() if table.horizontalHeaderItem(col) else f"Column {col + 1}"
            self.status.showMessage(f"Copied {header} cell value to clipboard.")

        self.update_selected_file_info(table, row)

    def update_selected_file_info(self, table, row):
        def value(col):
            item = table.item(row, col)
            return item.text() if item else ""

        full_path = value(8)
        self.selected_file_path = full_path

        info = (
            f"File Name:\n{value(0)}\n\n"
            f"Full Path:\n{full_path}\n\n"
            f"Extension:\n{value(1)}\n\n"
            f"Type:\n{value(4)}\n\n"
            f"Size:\n{value(3)} MB\n\n"
            f"Date Modified:\n{value(5)}\n\n"
            f"Date Created:\n{value(6)}\n\n"
            f"Attributes:\n{value(7)}\n\n"
            f"Folder:\n{value(2)}"
        )
        self.info_text.setText(info)

    def export_active_tab(self):
        table = self.get_active_table()
        if table is None or table.rowCount() == 0:
            QMessageBox.information(self, "Export", "No data to export in active tab.")
            return

        app_folder = get_app_folder()
        default_name = f"File_Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Excel Report",
            os.path.join(app_folder, default_name),
            "Excel Files (*.xlsx)"
        )

        if not path:
            return

        export_table_to_excel(table, COLUMNS, path)
        self.status.showMessage(f"Exported Excel report: {path}")

    def open_active_grid_window(self):
        table = self.get_active_table()
        if table is None or table.rowCount() == 0:
            QMessageBox.information(self, "Grid Window", "No active grid data to open.")
            return

        tab_name = self.tabs.tabText(self.tabs.currentIndex()) if self.tabs.currentIndex() >= 0 else "Results"
        grid_window = GridWindow(tab_name, table, self)
        if not hasattr(self, "detached_grid_windows"):
            self.detached_grid_windows = []
        self.detached_grid_windows.append(grid_window)
        grid_window.show()

    # ---------- File Actions ----------


    def open_clients_folder(self):
        from core.client_store import clients_root
        os.startfile(clients_root())

    def open_snapshot_store(self):
        from core.snapshots import get_snapshot_path
        snapshot_path = get_snapshot_path(getattr(self, "current_project", ""), getattr(self, "current_client", ""))
        if not os.path.exists(snapshot_path):
            QMessageBox.information(self, "Snapshots", "No snapshot store has been created yet.")
            return
        os.startfile(snapshot_path)

    def open_selected_native(self):
        if self.selected_file_path:
            self.open_file_native(self.selected_file_path)
            return

        table = self.get_active_table()
        if table is None:
            return

        row = table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Open File", "Please select a file row first.")
            return

        item = table.item(row, 8)
        if not item:
            return

        self.open_file_native(item.text())

    def open_file_native(self, path):
        if os.path.exists(path):
            os.startfile(path)
            self.add_recent_file(path)
            self.status.showMessage(f"Opened: {path}")
        else:
            QMessageBox.warning(self, "File Not Found", f"File not found:\n{path}")

    def add_recent_file(self, path):
        existing = [self.opened_docs.item(i).text() for i in range(self.opened_docs.count())]
        if path not in existing:
            self.opened_docs.addItem(path)

    def open_selected_folder(self):
        path = self.selected_file_path
        if not path and self.opened_docs.currentItem():
            path = self.opened_docs.currentItem().text()

        if not path:
            return

        folder = os.path.dirname(path)
        if os.path.exists(folder):
            os.startfile(folder)


    def closeEvent(self, event):
        if self.project_dirty or self.repository_dirty:
            reply = QMessageBox.question(
                self,
                "Save Changes",
                "Repository or Project settings have changed.\n\n"
                "Do you want to save changes before closing?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.Yes
            )

            if reply == QMessageBox.Cancel:
                event.ignore()
                return

            if reply == QMessageBox.Yes:
                self.save_current_project_data()

        event.accept()


def main():
    app = QApplication(sys.argv)
    window = X4DEngineeringExplorer()
    window.show()
    sys.exit(app.exec())
