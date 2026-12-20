import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from .model import Project, NoteEvent
from .renderer import SongRenderer


NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def note_label(note):
    return f"{NOTE_NAMES[note % 12]}{note // 12 - 1}"


class SC1TrackApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SC1TRACK")
        self.root.geometry("1180x760")
        self.project = Project.new()
        self.current_page = 0
        self.selected_note = tk.IntVar(value=60)
        self.tempo = tk.IntVar(value=120)
        self.status = tk.StringVar(value="Ready")
        self.cells = {}
        self._build_ui()
        self._refresh_grid()

    def _build_ui(self):
        self.root.configure(bg="#17191f")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#17191f")
        style.configure("TLabel", background="#17191f", foreground="#e7e9ef")
        style.configure("TButton", padding=5)
        style.configure("TSpinbox", fieldbackground="#252933", foreground="#f2f3f5")
        style.configure("Treeview", background="#20242d", fieldbackground="#20242d", foreground="#f2f3f5", rowheight=27)
        style.configure("Treeview.Heading", background="#303644", foreground="#ffffff")

        top = ttk.Frame(self.root, padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="SC1TRACK", font=("Segoe UI", 18, "bold")).pack(side="left", padx=(0, 20))
        ttk.Button(top, text="New", command=self.new_project).pack(side="left", padx=3)
        ttk.Button(top, text="Open", command=self.open_project).pack(side="left", padx=3)
        ttk.Button(top, text="Save", command=self.save_project).pack(side="left", padx=3)
        ttk.Button(top, text="Export WAV", command=self.export_wav).pack(side="left", padx=3)

        ttk.Label(top, text="Tempo").pack(side="left", padx=(24, 5))
        ttk.Spinbox(top, from_=20, to=300, width=6, textvariable=self.tempo, command=self.update_tempo).pack(side="left")

        ttk.Label(top, text="Note").pack(side="left", padx=(18, 5))
        ttk.Spinbox(top, from_=0, to=127, width=6, textvariable=self.selected_note).pack(side="left")
        ttk.Label(top, textvariable=self.status).pack(side="right")

        toolbar = ttk.Frame(self.root, padding=(10, 0, 10, 8))
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Previous page", command=lambda: self.change_page(-1)).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Next page", command=lambda: self.change_page(1)).pack(side="left", padx=3)
        self.page_label = ttk.Label(toolbar, text="Page 1 / 4")
        self.page_label.pack(side="left", padx=12)
        ttk.Label(toolbar, text="Left-click: note / trigger    Middle-click: note-off    Right-click: erase").pack(side="right")

        container = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        container.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(container, bg="#17191f", highlightthickness=0)
        vertical = ttk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        horizontal = ttk.Scrollbar(container, orient="horizontal", command=self.canvas.xview)
        self.grid_frame = ttk.Frame(self.canvas)
        self.grid_frame.bind("<Configure>", lambda event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vertical.pack(side="right", fill="y")
        horizontal.pack(side="bottom", fill="x")

        bottom = ttk.Frame(self.root, padding=10)
        bottom.pack(fill="x")
        ttk.Label(bottom, text="SC1 · 22 channels · 32,000 Hz · 8-bit DAC model").pack(side="left")
        ttk.Label(bottom, text="PCM tracks 7–12 are reserved for sample support").pack(side="right")

    def _refresh_grid(self):
        for child in self.grid_frame.winfo_children():
            child.destroy()
        self.cells.clear()
        ttk.Label(self.grid_frame, text="CH / INSTRUMENT", width=20).grid(row=0, column=0, sticky="w", padx=2, pady=3)
        for column in range(16):
            step = self.current_page * 16 + column
            ttk.Label(self.grid_frame, text=f"{step:03}", width=5, anchor="center").grid(row=0, column=column + 1, padx=1, pady=3)
        for row, track in enumerate(self.project.channels, start=1):
            ttk.Label(self.grid_frame, text=f"{track.number:02}  {track.name}", width=20).grid(row=row, column=0, sticky="w", padx=2, pady=2)
            for column in range(16):
                step = self.current_page * 16 + column
                event = track.events.get(step)
                text = "·"
                if event is not None:
                    text = "OFF" if event.note is None and not 13 <= track.number <= 16 else "NOI" if 13 <= track.number <= 16 else note_label(event.note)
                button = tk.Button(
                    self.grid_frame,
                    text=text,
                    width=5,
                    relief="flat",
                    bd=0,
                    bg="#343b49" if event is not None else "#222630",
                    fg="#ffffff" if event is not None else "#737b8c",
                    activebackground="#596b91",
                    command=lambda channel=track.number, position=step: self.place_note(channel, position),
                )
                button.bind("<Button-2>", lambda event, channel=track.number, position=step: self.place_note_off(channel, position))
                button.bind("<Button-3>", lambda event, channel=track.number, position=step: self.clear_note(channel, position))
                button.grid(row=row, column=column + 1, padx=1, pady=1)
                self.cells[(track.number, step)] = button
        self.page_label.configure(text=f"Page {self.current_page + 1} / 4")

    def place_note(self, channel, step):
        track = self.project.channels[channel - 1]
        if 7 <= channel <= 12:
            self.status.set("PCM sample editing is coming in a later milestone")
            return
        note = None if 13 <= channel <= 16 else self.selected_note.get()
        existing = track.events.get(step)
        if existing is not None:
            self.project.set_event(channel, step, None)
        else:
            self.project.set_event(channel, step, NoteEvent(note=note))
        self._refresh_grid()

    def place_note_off(self, channel, step):
        if 7 <= channel <= 12 or 13 <= channel <= 16:
            return
        self.project.set_event(channel, step, NoteEvent(note=None))
        self._refresh_grid()

    def clear_note(self, channel, step):
        self.project.set_event(channel, step, None)
        self._refresh_grid()

    def change_page(self, amount):
        self.current_page = max(0, min(3, self.current_page + amount))
        self._refresh_grid()

    def update_tempo(self):
        try:
            self.project.tempo = max(20, min(300, self.tempo.get()))
        except tk.TclError:
            self.status.set("Invalid tempo")

    def new_project(self):
        if messagebox.askyesno("New project", "Create a new SC1TRACK project? Unsaved changes will be lost."):
            self.project = Project.new()
            self.current_page = 0
            self.tempo.set(self.project.tempo)
            self._refresh_grid()
            self.status.set("New project")

    def open_project(self):
        path = filedialog.askopenfilename(filetypes=[("SC1TRACK project", "*.sc1t"), ("JSON", "*.json")])
        if not path:
            return
        try:
            self.project = Project.load(path)
            self.tempo.set(self.project.tempo)
            self.current_page = 0
            self._refresh_grid()
            self.status.set(f"Opened {Path(path).name}")
        except Exception as error:
            messagebox.showerror("Open failed", str(error))

    def save_project(self):
        path = filedialog.asksaveasfilename(defaultextension=".sc1t", filetypes=[("SC1TRACK project", "*.sc1t")])
        if not path:
            return
        try:
            self.update_tempo()
            self.project.save(path)
            self.status.set(f"Saved {Path(path).name}")
        except Exception as error:
            messagebox.showerror("Save failed", str(error))

    def export_wav(self):
        path = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("Wave audio", "*.wav")])
        if not path:
            return
        try:
            self.update_tempo()
            SongRenderer(self.project).export_wav(path)
            self.status.set(f"Exported {Path(path).name}")
            messagebox.showinfo("Export complete", f"Created {path}")
        except Exception as error:
            messagebox.showerror("Export failed", str(error))


def main():
    root = tk.Tk()
    SC1TrackApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
