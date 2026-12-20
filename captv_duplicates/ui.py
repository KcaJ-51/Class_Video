from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .core import DuplicateGroup, VideoFile, find_duplicates, list_video_files


def format_size(size: int) -> str:
    value = float(size)
    units = ("o", "Ko", "Mo", "Go", "To")
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "o":
                return f"{int(value)} o"
            if value < 10.0:
                return f"{value:.1f} {unit}"
            return f"{value:.0f} {unit}"
        value /= 1024.0
    raise AssertionError("Unité de taille introuvable")


class CapTVDuplicateApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Class_Video — Doublons CapTV")
        self.geometry("1100x700")
        self.minsize(850, 500)

        self.directory = tk.StringVar()
        self.recursive = tk.BooleanVar(value=False)
        self.status = tk.StringVar(
            value="Sélectionnez un dossier puis cliquez sur Analyser."
        )
        self.videos: list[VideoFile] = []
        self.groups: list[DuplicateGroup] = []
        self.group_rows: dict[str, DuplicateGroup] = {}
        self.file_rows: dict[str, VideoFile] = {}
        self.all_videos_row = ""

        self._build_widgets()

    def _build_widgets(self) -> None:
        controls = ttk.Frame(self, padding=10)
        controls.pack(fill="x")
        ttk.Label(controls, text="Dossier :").pack(side="left")
        ttk.Entry(controls, textvariable=self.directory).pack(
            side="left", fill="x", expand=True, padx=6
        )
        ttk.Button(controls, text="Parcourir…", command=self.choose_directory).pack(
            side="left"
        )
        ttk.Checkbutton(
            controls, text="Sous-dossiers", variable=self.recursive
        ).pack(side="left", padx=8)
        ttk.Button(controls, text="Analyser", command=self.analyze).pack(side="left")

        panes = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        panes.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        left = ttk.Frame(panes, padding=(0, 0, 5, 0))
        right = ttk.Frame(panes, padding=(5, 0, 0, 0))
        panes.add(left, weight=1)
        panes.add(right, weight=3)

        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)
        ttk.Label(left, text="Liste complète et groupes de doublons").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 5)
        )
        self.group_tree = ttk.Treeview(
            left,
            columns=("count", "reasons"),
            show="tree headings",
            selectmode="browse",
        )
        self.group_tree.heading("#0", text="Liste / groupe")
        self.group_tree.heading("count", text="Fichiers")
        self.group_tree.heading("reasons", text="Motifs")
        self.group_tree.column("#0", width=150, stretch=True)
        self.group_tree.column("count", width=60, anchor="center", stretch=False)
        self.group_tree.column("reasons", width=180, stretch=True)
        self.group_tree.grid(row=1, column=0, sticky="nsew")
        group_scroll = ttk.Scrollbar(
            left, orient="vertical", command=self.group_tree.yview
        )
        group_scroll.grid(row=1, column=1, sticky="ns")
        self.group_tree.configure(yscrollcommand=group_scroll.set)
        self.group_tree.bind("<<TreeviewSelect>>", self.show_group)

        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        ttk.Label(right, text="Fichiers — cliquez sur un nom pour le réutiliser").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 5)
        )
        self.file_tree = ttk.Treeview(
            right,
            columns=("size", "path"),
            show="tree headings",
            selectmode="browse",
        )
        self.file_tree.heading("#0", text="Nom du fichier")
        self.file_tree.heading("size", text="Taille")
        self.file_tree.heading("path", text="Dossier")
        self.file_tree.column("#0", width=360, stretch=True)
        self.file_tree.column("size", width=90, anchor="e", stretch=False)
        self.file_tree.column("path", width=360, stretch=True)
        self.file_tree.grid(row=1, column=0, sticky="nsew")
        file_scroll = ttk.Scrollbar(
            right, orient="vertical", command=self.file_tree.yview
        )
        file_scroll.grid(row=1, column=1, sticky="ns")
        self.file_tree.configure(yscrollcommand=file_scroll.set)
        self.file_tree.bind("<<TreeviewSelect>>", self.show_selected_name)

        name_frame = ttk.LabelFrame(
            self,
            text="Nom sélectionnable et modifiable — aucun renommage automatique",
            padding=8,
        )
        name_frame.pack(fill="x", padx=10, pady=(0, 5))
        name_frame.columnconfigure(0, weight=1)
        self.name_text = tk.Text(name_frame, height=3, wrap="none", undo=True)
        self.name_text.grid(row=0, column=0, sticky="nsew")
        name_scroll = ttk.Scrollbar(
            name_frame, orient="horizontal", command=self.name_text.xview
        )
        name_scroll.grid(row=1, column=0, sticky="ew")
        self.name_text.configure(xscrollcommand=name_scroll.set)
        self.name_text.bind("<Control-a>", self._select_all_event)

        name_buttons = ttk.Frame(name_frame)
        name_buttons.grid(row=2, column=0, sticky="e", pady=(6, 0))
        ttk.Button(
            name_buttons, text="Tout sélectionner", command=self.select_all_name
        ).pack(side="left", padx=(0, 5))
        ttk.Button(name_buttons, text="Copier le nom", command=self.copy_name).pack(
            side="left", padx=5
        )
        ttk.Button(
            name_buttons, text="Copier la sélection", command=self.copy_selection
        ).pack(side="left", padx=(5, 0))

        ttk.Label(self, textvariable=self.status, padding=(10, 5)).pack(fill="x")

    def choose_directory(self) -> None:
        selected = filedialog.askdirectory(
            parent=self, title="Sélectionner le dossier de vidéos CapTV"
        )
        if selected:
            self.directory.set(selected)

    def analyze(self) -> None:
        directory = self.directory.get().strip()
        if not directory:
            messagebox.showwarning(
                "Dossier manquant",
                "Sélectionnez un dossier à analyser.",
                parent=self,
            )
            return

        self.status.set("Analyse en cours…")
        self.update_idletasks()
        try:
            videos = list_video_files(directory, recursive=self.recursive.get())
            groups = find_duplicates(videos)
        except (OSError, ValueError) as error:
            self.videos = []
            self.groups = []
            self._populate_results()
            self.status.set("Analyse impossible.")
            messagebox.showerror("Analyse impossible", str(error), parent=self)
            return

        self.videos = videos
        self.groups = groups
        self._populate_results()
        duplicate_files = sum(len(group.files) for group in groups)
        self.status.set(
            f"{len(videos)} vidéo(s) — {len(groups)} groupe(s) de doublons — "
            f"{duplicate_files} fichier(s) concerné(s)."
        )

    def _populate_results(self) -> None:
        self.group_tree.delete(*self.group_tree.get_children())
        self.file_tree.delete(*self.file_tree.get_children())
        self.group_rows.clear()
        self.file_rows.clear()
        self._set_name("")

        self.all_videos_row = self.group_tree.insert(
            "",
            "end",
            text="Tous les fichiers",
            values=(len(self.videos), "Liste complète"),
        )
        for index, group in enumerate(self.groups, start=1):
            row = self.group_tree.insert(
                "",
                "end",
                text=f"Groupe {index}",
                values=(len(group.files), " • ".join(group.reasons)),
            )
            self.group_rows[row] = group

        target = (
            next(iter(self.group_rows), self.all_videos_row)
            if self.group_rows
            else self.all_videos_row
        )
        self.group_tree.selection_set(target)
        self.group_tree.focus(target)
        self.show_group()

    def show_group(self, _event: tk.Event | None = None) -> None:
        selection = self.group_tree.selection()
        if not selection:
            return
        selected_row = selection[0]
        if selected_row == self.all_videos_row:
            videos = self.videos
        else:
            group = self.group_rows.get(selected_row)
            if group is None:
                return
            videos = list(group.files)

        self.file_tree.delete(*self.file_tree.get_children())
        self.file_rows.clear()
        self._set_name("")
        for video in videos:
            row = self.file_tree.insert(
                "",
                "end",
                text=video.name,
                values=(format_size(video.size), str(video.path.parent)),
            )
            self.file_rows[row] = video

        children = self.file_tree.get_children()
        if children:
            self.file_tree.selection_set(children[0])
            self.file_tree.focus(children[0])
            self.show_selected_name()

    def show_selected_name(self, _event: tk.Event | None = None) -> None:
        selection = self.file_tree.selection()
        if not selection:
            self._set_name("")
            return
        video = self.file_rows.get(selection[0])
        self._set_name(video.name if video else "")

    def _set_name(self, name: str) -> None:
        self.name_text.delete("1.0", "end")
        self.name_text.insert("1.0", name)
        self.name_text.edit_reset()
        self.name_text.edit_modified(False)

    def select_all_name(self) -> None:
        self.name_text.tag_add("sel", "1.0", "end-1c")
        self.name_text.mark_set("insert", "1.0")
        self.name_text.focus_set()
        self.name_text.see("1.0")

    def _select_all_event(self, _event: tk.Event) -> str:
        self.select_all_name()
        return "break"

    def copy_name(self) -> None:
        name = self.name_text.get("1.0", "end-1c")
        if name:
            self._copy_to_clipboard(name, "Nom copié dans le presse-papiers.")

    def copy_selection(self) -> None:
        selection = self.name_text.tag_ranges("sel")
        if not selection:
            self.status.set("Sélectionnez d’abord une partie du nom à copier.")
            return
        selected_text = self.name_text.get(selection[0], selection[-1])
        self._copy_to_clipboard(selected_text, "Sélection copiée dans le presse-papiers.")

    def _copy_to_clipboard(self, text: str, confirmation: str) -> None:
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status.set(confirmation)


def main() -> None:
    app = CapTVDuplicateApp()
    app.mainloop()
