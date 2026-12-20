import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

from .model import Project, NoteEvent, Instrument
from .renderer import SongRenderer


NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def note_label(note):
    return f"{NOTE_NAMES[note % 12]}{note // 12 - 1}"


class FMInstrumentEditor:
    def __init__(self, app):
        self.app = app
        self.window = tk.Toplevel(app.root)
        self.window.title("SC1TRACK · FM Instrument Editor")
        self.window.geometry("900x690")
        self.window.configure(bg="#17191f")
        self.instrument_index = 0
        self.variables = {}
        self.loading = False
        self._build()
        self.refresh_list()
        self.load_instrument(0)

    def _build(self):
        style = ttk.Style()
        style.configure("Editor.TFrame", background="#17191f")
        style.configure("Editor.TLabel", background="#17191f", foreground="#e7e9ef")
        outer = ttk.Frame(self.window, padding=12, style="Editor.TFrame")
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="FM INSTRUMENTS", font=("Segoe UI", 16, "bold"), style="Editor.TLabel").pack(anchor="w")
        body = ttk.Frame(outer, style="Editor.TFrame")
        body.pack(fill="both", expand=True, pady=(12, 0))
        left = ttk.Frame(body, style="Editor.TFrame")
        left.pack(side="left", fill="y", padx=(0, 14))
        self.instrument_list = tk.Listbox(left, width=24, height=25, bg="#222630", fg="#f2f3f5", selectbackground="#596b91", relief="flat", highlightthickness=0)
        self.instrument_list.pack(fill="y", expand=True)
        self.instrument_list.bind("<<ListboxSelect>>", self._on_select)
        ttk.Button(left, text="Add instrument", command=self.add_instrument).pack(fill="x", pady=(8, 3))
        ttk.Button(left, text="Delete instrument", command=self.delete_instrument).pack(fill="x", pady=3)
        right = ttk.Frame(body, style="Editor.TFrame")
        right.pack(side="left", fill="both", expand=True)
        name_row = ttk.Frame(right, style="Editor.TFrame")
        name_row.pack(fill="x", pady=(0, 8))
        ttk.Label(name_row, text="Name", style="Editor.TLabel").pack(side="left")
        self.name_var = tk.StringVar()
        name_entry = ttk.Entry(name_row, textvariable=self.name_var, width=32)
        name_entry.pack(side="left", padx=8)
        name_entry.bind("<FocusOut>", lambda event: self.apply_changes())
        ttk.Label(name_row, text="Algorithm", style="Editor.TLabel").pack(side="left", padx=(14, 5))
        self.algorithm_var = tk.IntVar(value=7)
        algorithm = ttk.Combobox(name_row, state="readonly", width=5, values=tuple(range(8)), textvariable=self.algorithm_var)
        algorithm.pack(side="left")
        algorithm.bind("<<ComboboxSelected>>", lambda event: self.apply_changes())
        operators = ttk.Frame(right, style="Editor.TFrame")
        operators.pack(fill="both", expand=True)
        for index in range(4):
            group = ttk.LabelFrame(operators, text=f"Operator {index + 1}", padding=8)
            group.grid(row=index // 2, column=index % 2, sticky="nsew", padx=4, pady=4)
            self._add_spin(group, "Multiplier ×100", f"multiplier_{index}", 1, 3200, 0, 0)
            self._add_spin(group, "Detune (Hz)", f"detune_{index}", -32768, 32767, 1, 0)
            self._add_spin(group, "Output level", f"level_{index}", 0, 255, 2, 0)
            self._add_spin(group, "Attack frames", f"attack_{index}", 0, 1000000, 3, 0)
            self._add_spin(group, "Decay frames", f"decay_{index}", 0, 1000000, 4, 0)
            self._add_spin(group, "Sustain level", f"sustain_{index}", 0, 255, 5, 0)
            self._add_spin(group, "Release frames", f"release_{index}", 0, 1000000, 6, 0)
        operators.columnconfigure(0, weight=1)
        operators.columnconfigure(1, weight=1)
        operators.rowconfigure(0, weight=1)
        operators.rowconfigure(1, weight=1)
        actions = ttk.Frame(right, style="Editor.TFrame")
        actions.pack(fill="x", pady=(8, 0))
        ttk.Button(actions, text="Apply changes", command=self.apply_changes).pack(side="left")
        ttk.Label(actions, text="Multiplier 100 = 1.00×", style="Editor.TLabel").pack(side="left", padx=12)

    def _add_spin(self, parent, label, key, minimum, maximum, row, column):
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky="w", padx=4, pady=4)
        variable = tk.IntVar()
        self.variables[key] = variable
        spin = ttk.Spinbox(parent, from_=minimum, to=maximum, textvariable=variable, width=12)
        spin.grid(row=row, column=column + 1, sticky="w", padx=4, pady=4)
        spin.bind("<FocusOut>", lambda event: self.apply_changes())
        spin.bind("<Return>", lambda event: self.apply_changes())

    def refresh_list(self):
        self.instrument_list.delete(0, tk.END)
        for index, instrument in enumerate(self.app.project.instruments):
            self.instrument_list.insert(tk.END, f"{index:02} · {instrument.name}")
        if self.app.project.instruments:
            self.instrument_list.selection_set(self.instrument_index)

    def _on_select(self, event=None):
        selection = self.instrument_list.curselection()
        if not selection:
            return
        self.apply_changes()
        self.load_instrument(selection[0])

    def load_instrument(self, index):
        if not self.app.project.instruments:
            return
        self.instrument_index = max(0, min(index, len(self.app.project.instruments) - 1))
        instrument = self.app.project.instruments[self.instrument_index]
        self.loading = True
        self.name_var.set(instrument.name)
        self.algorithm_var.set(instrument.algorithm)
        values = {}
        for operator_index in range(4):
            values[f"multiplier_{operator_index}"] = instrument.multipliers[operator_index]
            values[f"detune_{operator_index}"] = instrument.detunes[operator_index]
            values[f"level_{operator_index}"] = instrument.operator_levels[operator_index]
            values[f"attack_{operator_index}"] = instrument.operator_attack_frames[operator_index]
            values[f"decay_{operator_index}"] = instrument.operator_decay_frames[operator_index]
            values[f"sustain_{operator_index}"] = instrument.operator_sustain_levels[operator_index]
            values[f"release_{operator_index}"] = instrument.operator_release_frames[operator_index]
        for key, value in values.items():
            self.variables[key].set(value)
        self.loading = False
        self.instrument_list.selection_clear(0, tk.END)
        self.instrument_list.selection_set(self.instrument_index)

    def apply_changes(self):
        if self.loading or not self.app.project.instruments:
            return
        try:
            instrument = self.app.project.instruments[self.instrument_index]
            instrument.name = self.name_var.get().strip() or f"Instrument {self.instrument_index + 1}"
            instrument.algorithm = max(0, min(7, self.algorithm_var.get()))
            for index in range(4):
                instrument.multipliers[index] = max(1, min(3200, self.variables[f"multiplier_{index}"].get()))
                instrument.detunes[index] = max(-32768, min(32767, self.variables[f"detune_{index}"].get()))
                instrument.operator_levels[index] = max(0, min(255, self.variables[f"level_{index}"].get()))
                instrument.operator_attack_frames[index] = max(0, self.variables[f"attack_{index}"].get())
                instrument.operator_decay_frames[index] = max(0, self.variables[f"decay_{index}"].get())
                instrument.operator_sustain_levels[index] = max(0, min(255, self.variables[f"sustain_{index}"].get()))
                instrument.operator_release_frames[index] = max(0, self.variables[f"release_{index}"].get())
            self.refresh_list()
            self.app.status.set(f"Edited {instrument.name}")
        except (tk.TclError, ValueError, IndexError):
            self.app.status.set("Enter valid numeric instrument values")

    def add_instrument(self):
        self.apply_changes()
        self.app.project.instruments.append(Instrument(name=f"Instrument {len(self.app.project.instruments) + 1}"))
        self.instrument_index = len(self.app.project.instruments) - 1
        self.refresh_list()
        self.load_instrument(self.instrument_index)
        self.app.refresh_instrument_choices()

    def delete_instrument(self):
        if len(self.app.project.instruments) <= 1:
            messagebox.showwarning("Cannot delete", "A project must keep at least one FM instrument.", parent=self.window)
            return
        self.apply_changes()
        del self.app.project.instruments[self.instrument_index]
        for track in self.app.project.channels:
            for event in track.events.values():
                event.instrument = max(0, min(event.instrument, len(self.app.project.instruments) - 1))
        self.instrument_index = max(0, self.instrument_index - 1)
        self.refresh_list()
        self.load_instrument(self.instrument_index)
        self.app.refresh_instrument_choices()


class SC1TrackApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SC1TRACK")
        self.root.geometry("1180x760")
        self.project = Project.new()
        self.current_page = 0
        self.selected_note = tk.IntVar(value=60)
        self.selected_instrument = tk.IntVar(value=0)
        self.tempo = tk.IntVar(value=120)
        self.status = tk.StringVar(value="Ready")
        self.cells = {}
        self.instrument_editor = None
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
        ttk.Button(top, text="FM Instruments", command=self.open_instrument_editor).pack(side="left", padx=3)
        ttk.Label(top, text="Tempo").pack(side="left", padx=(16, 5))
        ttk.Spinbox(top, from_=20, to=300, width=6, textvariable=self.tempo, command=self.update_tempo).pack(side="left")
        ttk.Label(top, text="Note").pack(side="left", padx=(12, 5))
        ttk.Spinbox(top, from_=0, to=127, width=6, textvariable=self.selected_note).pack(side="left")
        ttk.Label(top, text="FM instrument").pack(side="left", padx=(12, 5))
        self.instrument_choice = tk.StringVar()
        self.instrument_combo = ttk.Combobox(top, state="readonly", width=16, textvariable=self.instrument_choice)
        self.instrument_combo.pack(side="left")
        self.instrument_combo.bind("<<ComboboxSelected>>", self._select_instrument)
        ttk.Label(top, textvariable=self.status).pack(side="right")
        self.refresh_instrument_choices()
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

    def refresh_instrument_choices(self):
        names = [f"{index}: {item.name}" for index, item in enumerate(self.project.instruments)]
        self.instrument_combo["values"] = names
        self.selected_instrument.set(max(0, min(self.selected_instrument.get(), len(names) - 1)))
        self.instrument_combo.current(self.selected_instrument.get())

    def _select_instrument(self, event=None):
        self.selected_instrument.set(max(0, self.instrument_combo.current()))

    def open_instrument_editor(self):
        if self.instrument_editor is not None and self.instrument_editor.window.winfo_exists():
            self.instrument_editor.window.lift()
            return
        self.instrument_editor = FMInstrumentEditor(self)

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
            instrument = self.selected_instrument.get() if 17 <= channel <= 22 else 0
            self.project.set_event(channel, step, NoteEvent(note=note, instrument=instrument))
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
            if self.instrument_editor is not None and self.instrument_editor.window.winfo_exists():
                self.instrument_editor.window.destroy()
                self.instrument_editor = None
            self.project = Project.new()
            self.current_page = 0
            self.tempo.set(self.project.tempo)
            self.selected_instrument.set(0)
            self.refresh_instrument_choices()
            self._refresh_grid()
            self.status.set("New project")

    def open_project(self):
        path = filedialog.askopenfilename(filetypes=[("SC1TRACK project", "*.sc1t"), ("JSON", "*.json")])
        if not path:
            return
        try:
            if self.instrument_editor is not None and self.instrument_editor.window.winfo_exists():
                self.instrument_editor.window.destroy()
                self.instrument_editor = None
            self.project = Project.load(path)
            self.tempo.set(self.project.tempo)
            self.current_page = 0
            self.selected_instrument.set(0)
            self.refresh_instrument_choices()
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
            if self.instrument_editor is not None and self.instrument_editor.window.winfo_exists():
                self.instrument_editor.apply_changes()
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
            if self.instrument_editor is not None and self.instrument_editor.window.winfo_exists():
                self.instrument_editor.apply_changes()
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
