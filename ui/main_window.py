import customtkinter as ctk
import tkinter as tk
from tkinter import ttk

from core.paths import APP_NAME

class X4DEngineeringExplorer(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1400x850")
        self.build_ui()

    def build_ui(self):
        toolbar = ctk.CTkFrame(self)
        toolbar.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(
            toolbar,
            text="X4D Engineering Explorer",
            font=("Segoe UI", 20, "bold")
        ).pack(side="left", padx=10)

        ctk.CTkButton(toolbar, text="Add Folder").pack(side="left", padx=5)
        ctk.CTkButton(toolbar, text="Scan").pack(side="left", padx=5)
        ctk.CTkButton(toolbar, text="Stop").pack(side="left", padx=5)
        ctk.CTkButton(toolbar, text="Export").pack(side="left", padx=5)

        main_pane = ttk.PanedWindow(self, orient="horizontal")
        main_pane.pack(fill="both", expand=True, padx=10, pady=10)

        left = ttk.Frame(main_pane)
        right = ttk.Frame(main_pane)
        main_pane.add(left, weight=4)
        main_pane.add(right, weight=2)

        self.notebook = ttk.Notebook(left)
        self.notebook.pack(fill="both", expand=True)

        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="Welcome")

        columns = ("Name", "Path", "Type", "Size", "Modified")
        tree = ttk.Treeview(tab, columns=columns, show="headings")
        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=160)
        tree.pack(fill="both", expand=True)

        ctk.CTkLabel(right, text="Preview Canvas", font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=10, pady=10)

        self.preview_canvas = tk.Canvas(right, bg="white", height=450)
        self.preview_canvas.pack(fill="both", expand=True, padx=10, pady=5)

        ctk.CTkLabel(right, text="Preview / Metadata").pack(anchor="w", padx=10)
        self.preview_text = ctk.CTkTextbox(right, height=160)
        self.preview_text.pack(fill="x", padx=10, pady=5)
        self.preview_text.insert("end", "Preview framework placeholder. Next step: connect scan engine and preview manager.")

        self.status = ctk.CTkLabel(self, text="Ready")
        self.status.pack(fill="x", padx=10, pady=5)
