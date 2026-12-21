import tkinter as tk
from copy import deepcopy
from tkinter import filedialog, messagebox, simpledialog, ttk
from pathlib import Path
import wave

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
            self._add_spin(group, "Multiplier ×100", f"multiplier_{index}", 1, 1600, 0, 0)
            self._add_spin(group, "Detune (Hz)", f"detune_{index}", -1000, 1000, 1, 0)
            self._add_spin(group, "Output level", f"level_{index}", 0, 255, 2, 0)
            self._add_spin(group, "Attack frames", f"attack_{index}", 1, 1000000, 3, 0)
            self._add_spin(group, "Decay frames", f"decay_{index}", 1, 1000000, 4, 0)
            self._add_spin(group, "Sustain level", f"sustain_{index}", 0, 255, 5, 0)
            self._add_spin(group, "Release frames", f"release_{index}", 1, 1000000, 6, 0)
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
                instrument.multipliers[index] = max(1, min(1600, self.variables[f"multiplier_{index}"].get()))
                instrument.detunes[index] = max(-1000, min(1000, self.variables[f"detune_{index}"].get()))
                instrument.operator_levels[index] = max(0, min(255, self.variables[f"level_{index}"].get()))
                instrument.operator_attack_frames[index] = max(1, self.variables[f"attack_{index}"].get())
                instrument.operator_decay_frames[index] = max(1, self.variables[f"decay_{index}"].get())
                instrument.operator_sustain_levels[index] = max(0, min(255, self.variables[f"sustain_{index}"].get()))
                instrument.operator_release_frames[index] = max(1, self.variables[f"release_{index}"].get())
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
                if event.instrument > self.instrument_index:
                    event.instrument -= 1
                elif event.instrument == self.instrument_index:
                    event.instrument = 0
        for pattern in self.app.project.pattern_data:
            for channel_events in pattern:
                for event in channel_events.values():
                    if event.instrument > self.instrument_index:
                        event.instrument -= 1
                    elif event.instrument == self.instrument_index:
                        event.instrument = 0
        self.app.project.store_pattern()
        self.instrument_index = max(0, min(self.instrument_index - 1, len(self.app.project.instruments) - 1))
        self.refresh_list()
        self.load_instrument(self.instrument_index)
        self.app.refresh_instrument_choices()


class SC1TrackApp:
    def __init__(self, root):
        self.root = root
        self.root.title("SC1TRACK")
        self.root.geometry("1450x860")
        self.root.minsize(1180, 720)
        self.project = Project.new()
        self.current_page = 0
        self.selected_note = tk.IntVar(value=60)
        self.selected_event_volume = tk.IntVar(value=255)
        self.selected_effect = tk.StringVar(value="NONE")
        self.selected_effect_value = tk.IntVar(value=0)
        self.pattern_length_value = tk.IntVar(value=64)
        self.selected_pcm_channel = tk.IntVar(value=7)
        self.pcm_loop = tk.BooleanVar(value=False)
        self.pcm_loop_start = tk.IntVar(value=0)
        self.pcm_loop_end = tk.IntVar(value=0)
        self.audio_output = None
        self.selected_instrument = tk.IntVar(value=0)
        self.tempo = tk.IntVar(value=120)
        self.status = tk.StringVar(value="Ready")
        self.cells = {}
        self.undo_stack = []
        self.redo_stack = []
        self.history_limit = 200
        self.pattern_clipboard = None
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
        ttk.Button(top, text="Undo", command=self.undo).pack(side="left", padx=3)
        ttk.Button(top, text="Redo", command=self.redo).pack(side="left", padx=3)
        ttk.Button(top, text="Play", command=self.play_song).pack(side="left", padx=3)
        ttk.Button(top, text="Stop", command=self.stop_song).pack(side="left", padx=3)
        ttk.Button(top, text="Export WAV", command=self.export_wav).pack(side="left", padx=3)
        ttk.Button(top, text="Record WAV", command=self.record_wav).pack(side="left", padx=3)
        ttk.Button(top, text="FM Instruments", command=self.open_instrument_editor).pack(side="left", padx=3)
        ttk.Label(top, text="Tempo").pack(side="left", padx=(16, 5))
        ttk.Spinbox(top, from_=20, to=300, width=6, textvariable=self.tempo, command=self.update_tempo).pack(side="left")
        ttk.Label(top, text="Note").pack(side="left", padx=(12, 5))
        ttk.Spinbox(top, from_=0, to=127, width=6, textvariable=self.selected_note).pack(side="left")
        ttk.Label(top, text="Velocity").pack(side="left", padx=(10, 4))
        ttk.Spinbox(top, from_=0, to=255, width=5, textvariable=self.selected_event_volume).pack(side="left")
        ttk.Label(top, text="Effect").pack(side="left", padx=(10, 4))
        effect_combo = ttk.Combobox(top, state="readonly", width=9, textvariable=self.selected_effect, values=("NONE", "PITCH", "PAN", "VOLUME", "VIBRATO", "TREMOLO", "ARPEGGIO"))
        effect_combo.pack(side="left")
        ttk.Spinbox(top, from_=-127, to=255, width=5, textvariable=self.selected_effect_value).pack(side="left", padx=(3, 5))
        ttk.Label(top, text="Pattern steps").pack(side="left", padx=(10, 4))
        pattern_length_spin = ttk.Spinbox(top, from_=1, to=256, width=5, textvariable=self.pattern_length_value, command=self.update_pattern_length)
        pattern_length_spin.pack(side="left")
        pattern_length_spin.bind("<FocusOut>", lambda event: self.update_pattern_length())
        ttk.Label(top, text="FM instrument").pack(side="left", padx=(10, 5))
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
        self.page_label.pack(side="left", padx=8)
        ttk.Button(toolbar, text="Previous pattern", command=lambda: self.select_pattern(-1)).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Next pattern", command=lambda: self.select_pattern(1)).pack(side="left", padx=3)
        ttk.Button(toolbar, text="New pattern", command=lambda: self.change_pattern(True)).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Clone pattern", command=lambda: self.change_pattern(True, True)).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Copy pattern", command=self.copy_pattern).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Paste pattern", command=self.paste_pattern).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Rename pattern", command=self.rename_pattern).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Delete pattern", command=self.delete_pattern).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Add to song", command=self.add_pattern_to_song).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Remove from song", command=self.remove_pattern_from_song).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Automation", command=self.open_automation_editor).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Master FX", command=self.open_master_effects).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Channel setup", command=self.open_channel_editor).pack(side="left", padx=3)
        ttk.Label(toolbar, text="Left: note    Middle: note-off    Right: erase").pack(side="right")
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
        piano = ttk.Frame(self.root, padding=(10, 0, 10, 4))
        piano.pack(fill="x")
        ttk.Label(piano, text="Keyboard").pack(side="left", padx=(0, 8))
        for key_index, key_name in enumerate(NOTE_NAMES):
            ttk.Button(piano, text=key_name, width=4, command=lambda offset=key_index: self.selected_note.set((self.selected_note.get() // 12) * 12 + offset)).pack(side="left", padx=1)
        pcm = ttk.Frame(self.root, padding=(10, 0, 10, 4))
        pcm.pack(fill="x")
        ttk.Label(pcm, text="PCM channel").pack(side="left")
        pcm_channel = ttk.Spinbox(pcm, from_=7, to=12, width=4, textvariable=self.selected_pcm_channel, command=self.load_pcm_channel_settings)
        pcm_channel.pack(side="left", padx=5)
        pcm_channel.bind("<FocusOut>", lambda event: self.load_pcm_channel_settings())
        ttk.Checkbutton(pcm, text="Loop", variable=self.pcm_loop, command=self.apply_pcm_settings).pack(side="left", padx=5)
        ttk.Label(pcm, text="Loop start").pack(side="left")
        loop_start = ttk.Spinbox(pcm, from_=0, to=2147483647, width=8, textvariable=self.pcm_loop_start)
        loop_start.pack(side="left", padx=4)
        loop_start.bind("<FocusOut>", lambda event: self.apply_pcm_settings())
        ttk.Label(pcm, text="Loop end").pack(side="left")
        loop_end = ttk.Spinbox(pcm, from_=0, to=2147483647, width=8, textvariable=self.pcm_loop_end)
        loop_end.pack(side="left", padx=4)
        loop_end.bind("<FocusOut>", lambda event: self.apply_pcm_settings())
        ttk.Button(pcm, text="Import PCM WAV", command=self.import_pcm).pack(side="left", padx=5)
        ttk.Button(pcm, text="Trim to loop points", command=self.trim_pcm).pack(side="left", padx=3)
        ttk.Button(pcm, text="Normalize", command=self.normalize_pcm).pack(side="left", padx=3)
        ttk.Button(pcm, text="Clear sample", command=self.clear_pcm).pack(side="left", padx=3)
        ttk.Button(pcm, text="Waveform", command=self.open_pcm_waveform).pack(side="left", padx=3)
        bottom = ttk.Frame(self.root, padding=10)
        bottom.pack(fill="x")
        ttk.Label(bottom, text="SC1 · 22 channels · 32,000 Hz · 8-bit DAC model").pack(side="left")
        self.arrangement_label = ttk.Label(bottom, text="")
        self.arrangement_label.pack(side="right")
        self._refresh_arrangement_label()
        self.root.bind("<Control-z>", lambda event: self.undo())
        self.root.bind("<Control-y>", lambda event: self.redo())
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)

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
                text = "·" if step < self.project.pattern_length else ""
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
                    state="normal" if step < self.project.pattern_length else "disabled",
                    command=lambda channel=track.number, position=step: self.place_note(channel, position),
                )
                button.bind("<Button-2>", lambda event, channel=track.number, position=step: self.place_note_off(channel, position))
                button.bind("<Button-3>", lambda event, channel=track.number, position=step: self.clear_note(channel, position))
                button.grid(row=row, column=column + 1, padx=1, pady=1)
                self.cells[(track.number, step)] = button
        page_count = (self.project.pattern_length + 15) // 16
        self.page_label.configure(text=f"{self.project.pattern_names[self.project.current_pattern]} · Page {self.current_page + 1} / {page_count}")

    def _capture_pattern_state(self):
        self.project.store_pattern()
        return self.project.current_pattern, deepcopy(self.project.pattern_data[self.project.current_pattern])

    def _record_pattern_edit(self):
        self.undo_stack.append(self._capture_pattern_state())
        if len(self.undo_stack) > self.history_limit:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def _restore_pattern_state(self, state):
        pattern_index, events = state
        if not 0 <= pattern_index < len(self.project.pattern_data):
            return False
        self.project.pattern_data[pattern_index] = deepcopy(events)
        self.project.current_pattern = pattern_index
        for track, channel_events in zip(self.project.channels, events):
            track.events = deepcopy(channel_events)
        self.current_page = min(self.current_page, (self.project.pattern_length - 1) // 16)
        self._refresh_grid()
        self._refresh_arrangement_label()
        return True

    def undo(self):
        if not self.undo_stack:
            self.status.set("Nothing to undo")
            return
        self.redo_stack.append(self._capture_pattern_state())
        state = self.undo_stack.pop()
        if self._restore_pattern_state(state):
            self.status.set("Undo")

    def redo(self):
        if not self.redo_stack:
            self.status.set("Nothing to redo")
            return
        self.undo_stack.append(self._capture_pattern_state())
        state = self.redo_stack.pop()
        if self._restore_pattern_state(state):
            self.status.set("Redo")

    def _clear_history(self):
        self.undo_stack.clear()
        self.redo_stack.clear()

    def place_note(self, channel, step):
        track = self.project.channels[channel - 1]
        if 7 <= channel <= 12:
            if not track.pcm_samples:
                self.status.set(f"Import a WAV sample for {track.name} first")
                return
            note = 60
        else:
            note = None if 13 <= channel <= 16 else self.selected_note.get()
        existing = track.events.get(step)
        self._record_pattern_edit()
        if existing is not None:
            self.project.set_event(channel, step, None)
        else:
            instrument = self.selected_instrument.get() if 17 <= channel <= 22 else 0
            effect = self.selected_effect.get().lower()
            effect_value = self.selected_effect_value.get() if effect != "none" else 0
            self.project.set_event(channel, step, NoteEvent(note=note, instrument=instrument, volume=self.selected_event_volume.get(), effect=effect, effect_value=effect_value))
        self._refresh_grid()

    def place_note_off(self, channel, step):
        if 7 <= channel <= 12 or 13 <= channel <= 16:
            return
        self._record_pattern_edit()
        self.project.set_event(channel, step, NoteEvent(note=None))
        self._refresh_grid()

    def clear_note(self, channel, step):
        if step not in self.project.channels[channel - 1].events:
            return
        self._record_pattern_edit()
        self.project.set_event(channel, step, None)
        self._refresh_grid()

    def change_page(self, amount):
        self.current_page = max(0, min((self.project.pattern_length - 1) // 16, self.current_page + amount))
        self._refresh_grid()

    def select_pattern(self, amount):
        index = max(0, min(len(self.project.pattern_names) - 1, self.project.current_pattern + amount))
        self.project.select_pattern(index)
        self.current_page = 0
        self._refresh_grid()
        self.status.set(f"Selected {self.project.pattern_names[index]}")

    def change_pattern(self, create, duplicate=False):
        self._clear_history()
        if create:
            self.project.add_pattern(duplicate=duplicate)
            self.current_page = 0
            self._refresh_grid()
            self._refresh_arrangement_label()
            self.status.set("Created pattern")
        else:
            self.project.select_pattern(max(0, min(len(self.project.pattern_names) - 1, self.project.current_pattern + 1)))
            self._refresh_grid()

    def copy_pattern(self):
        self.project.store_pattern()
        self.pattern_clipboard = deepcopy(self.project.pattern_data[self.project.current_pattern])
        self.status.set(f"Copied {self.project.pattern_names[self.project.current_pattern]}")

    def paste_pattern(self):
        if self.pattern_clipboard is None:
            self.status.set("Pattern clipboard is empty")
            return
        self._record_pattern_edit()
        events = deepcopy(self.pattern_clipboard)
        self.project.pattern_data[self.project.current_pattern] = events
        for track, channel_events in zip(self.project.channels, events):
            track.events = deepcopy(channel_events)
        self._refresh_grid()
        self.status.set(f"Pasted pattern into {self.project.pattern_names[self.project.current_pattern]}")

    def rename_pattern(self):
        current_name = self.project.pattern_names[self.project.current_pattern]
        name = simpledialog.askstring("Rename pattern", "Pattern name:", initialvalue=current_name, parent=self.root)
        if name and name.strip():
            self.project.pattern_names[self.project.current_pattern] = name.strip()
            self._refresh_grid()
            self._refresh_arrangement_label()

    def delete_pattern(self):
        if len(self.project.pattern_names) <= 1:
            messagebox.showwarning("Cannot delete", "A project must contain at least one pattern.")
            return
        self._clear_history()
        self.project.delete_pattern()
        self.current_page = 0
        self._refresh_grid()
        self._refresh_arrangement_label()

    def add_pattern_to_song(self):
        self.project.add_to_song_order()
        self._refresh_arrangement_label()
        self.status.set("Added pattern to song arrangement")

    def remove_pattern_from_song(self):
        self.project.remove_from_song_order()
        self._refresh_arrangement_label()
        self.status.set("Removed final arrangement entry")

    def _refresh_arrangement_label(self):
        names = [self.project.pattern_names[index] for index in self.project.song_order]
        self.arrangement_label.configure(text="Song: " + " → ".join(names))

    def import_pcm(self):
        path = filedialog.askopenfilename(filetypes=[("PCM WAV", "*.wav"), ("All files", "*.*")])
        if not path:
            return
        try:
            with wave.open(path, "rb") as source:
                channels = source.getnchannels()
                width = source.getsampwidth()
                rate = source.getframerate()
                frames = source.getnframes()
                if width not in (1, 2):
                    raise ValueError("Only 8-bit and 16-bit PCM WAV files are supported.")
                if not 8000 <= rate <= 32000:
                    raise ValueError("SC1 PCM sample rates must be between 8000 and 32000 Hz.")
                raw = source.readframes(frames)
            values = []
            frame_width = width * channels
            for offset in range(0, len(raw), frame_width):
                frame = raw[offset:offset + frame_width]
                samples = []
                for channel_index in range(channels):
                    sample_bytes = frame[channel_index * width:(channel_index + 1) * width]
                    sample = (sample_bytes[0] - 128) * 256 if width == 1 else int.from_bytes(sample_bytes, "little", signed=True)
                    samples.append(sample)
                values.append(sum(samples) // len(samples))
            track = self.project.channels[self.selected_pcm_channel.get() - 1]
            track.pcm_samples = values
            track.pcm_sample_rate = rate
            track.pcm_loop = self.pcm_loop.get()
            track.pcm_loop_start = 0
            track.pcm_loop_end = len(values)
            self.pcm_loop_start.set(0)
            self.pcm_loop_end.set(len(values))
            self.status.set(f"Imported {Path(path).name} into {track.name}")
            self._refresh_grid()
        except Exception as error:
            messagebox.showerror("PCM import failed", str(error))

    def load_pcm_channel_settings(self):
        try:
            track = self.project.channels[self.selected_pcm_channel.get() - 1]
            self.pcm_loop.set(track.pcm_loop)
            self.pcm_loop_start.set(track.pcm_loop_start)
            self.pcm_loop_end.set(track.pcm_loop_end or len(track.pcm_samples))
        except (tk.TclError, IndexError):
            return

    def open_pcm_waveform(self):
        try:
            track = self.project.channels[self.selected_pcm_channel.get() - 1]
            if not track.pcm_samples:
                self.status.set("No PCM sample loaded")
                return
            window = tk.Toplevel(self.root)
            window.title(f"SC1TRACK · {track.name} Waveform")
            window.geometry("940x390")
            body = ttk.Frame(window, padding=12)
            body.pack(fill="both", expand=True)
            canvas = tk.Canvas(body, width=900, height=270, bg="#11151c", highlightthickness=0)
            canvas.pack(fill="both", expand=True)
            width = 900
            height = 270
            middle = height // 2
            canvas.create_line(0, middle, width, middle, fill="#454d5c")
            count = len(track.pcm_samples)
            for x in range(width):
                start = x * count // width
                end = max(start + 1, (x + 1) * count // width)
                segment = track.pcm_samples[start:min(count, end)]
                if not segment:
                    continue
                low = min(segment)
                high = max(segment)
                top = middle - high * (middle - 8) // 32768
                bottom = middle - low * (middle - 8) // 32768
                canvas.create_line(x, top, x, bottom, fill="#83b5ff")
            start_value = self.pcm_loop_start.get()
            end_value = self.pcm_loop_end.get() or count
            start_line = canvas.create_line(start_value * width // count, 0, start_value * width // count, height, fill="#f2c14e", width=2)
            end_line = canvas.create_line(end_value * width // count, 0, end_value * width // count, height, fill="#e87979", width=2)
            selection = tk.StringVar(value="Left click: loop start · Right click: loop end")
            ttk.Label(body, textvariable=selection).pack(anchor="w", pady=6)
            def set_start(event):
                value = max(0, min(count, event.x * count // width))
                self.pcm_loop_start.set(value)
                selection.set(f"Loop start: {value} samples")
                canvas.coords(start_line, value * width // count, 0, value * width // count, height)
            def set_end(event):
                value = max(0, min(count, event.x * count // width))
                self.pcm_loop_end.set(value)
                selection.set(f"Loop end: {value} samples")
                canvas.coords(end_line, value * width // count, 0, value * width // count, height)
            canvas.bind("<Button-1>", set_start)
            canvas.bind("<Button-3>", set_end)
            buttons = ttk.Frame(body)
            buttons.pack(fill="x", pady=(8, 0))
            def apply_and_close():
                self.apply_pcm_settings()
                window.destroy()
            ttk.Button(buttons, text="Apply loop points", command=apply_and_close).pack(side="left")
            ttk.Button(buttons, text="Trim to selection", command=lambda: (self.trim_pcm(), window.destroy())).pack(side="left", padx=6)
            ttk.Button(buttons, text="Close", command=window.destroy).pack(side="right")
        except (tk.TclError, IndexError) as error:
            self.status.set(str(error))

    def trim_pcm(self):
        try:
            track = self.project.channels[self.selected_pcm_channel.get() - 1]
            if not track.pcm_samples:
                self.status.set("No PCM sample loaded")
                return
            start = max(0, min(len(track.pcm_samples), self.pcm_loop_start.get()))
            end_value = self.pcm_loop_end.get()
            end = len(track.pcm_samples) if end_value <= 0 else max(0, min(len(track.pcm_samples), end_value))
            if start >= end:
                raise ValueError("Trim start must be before trim end")
            track.pcm_samples = track.pcm_samples[start:end]
            track.pcm_loop_start = 0
            track.pcm_loop_end = len(track.pcm_samples)
            self.pcm_loop_start.set(0)
            self.pcm_loop_end.set(len(track.pcm_samples))
            self.status.set(f"Trimmed {track.name} to {len(track.pcm_samples)} samples")
        except (tk.TclError, ValueError, IndexError) as error:
            self.status.set(str(error))

    def normalize_pcm(self):
        try:
            track = self.project.channels[self.selected_pcm_channel.get() - 1]
            if not track.pcm_samples:
                self.status.set("No PCM sample loaded")
                return
            peak = max(abs(value) for value in track.pcm_samples)
            if peak == 0:
                self.status.set("The PCM sample is silent")
                return
            track.pcm_samples = [max(-32768, min(32767, value * 32767 // peak)) for value in track.pcm_samples]
            self.status.set(f"Normalized {track.name}")
        except (tk.TclError, IndexError) as error:
            self.status.set(str(error))

    def clear_pcm(self):
        try:
            track = self.project.channels[self.selected_pcm_channel.get() - 1]
            track.pcm_samples = []
            track.pcm_loop = False
            track.pcm_loop_start = 0
            track.pcm_loop_end = 0
            track.events.clear()
            self.pcm_loop.set(False)
            self.pcm_loop_start.set(0)
            self.pcm_loop_end.set(0)
            self.project.store_pattern()
            self._refresh_grid()
            self.status.set(f"Cleared {track.name}")
        except (tk.TclError, IndexError) as error:
            self.status.set(str(error))

    def apply_pcm_settings(self):
        try:
            track = self.project.channels[self.selected_pcm_channel.get() - 1]
            if not track.pcm_samples:
                return
            start = max(0, min(len(track.pcm_samples), self.pcm_loop_start.get()))
            end_value = self.pcm_loop_end.get()
            end = len(track.pcm_samples) if end_value <= 0 else max(0, min(len(track.pcm_samples), end_value))
            if start > end:
                raise ValueError("Loop start must not exceed loop end")
            track.pcm_loop = self.pcm_loop.get()
            track.pcm_loop_start = start
            track.pcm_loop_end = end
            self.status.set(f"PCM settings updated for {track.name}")
        except (tk.TclError, ValueError, IndexError) as error:
            self.status.set(str(error))

    def update_pattern_length(self):
        try:
            value = max(1, min(256, self.pattern_length_value.get()))
            self.project.pattern_length = value
            for pattern in self.project.pattern_data:
                for channel_events in pattern:
                    for step in list(channel_events):
                        if step >= value:
                            del channel_events[step]
            for index, track in enumerate(self.project.channels):
                track.events = dict(self.project.pattern_data[self.project.current_pattern][index])
                track.automation = {step: settings for step, settings in track.automation.items() if step < value}
            self.project.store_pattern()
            self.current_page = min(self.current_page, (value - 1) // 16)
            self._refresh_grid()
            self.status.set(f"Pattern length: {value} steps")
        except tk.TclError:
            self.status.set("Invalid pattern length")

    def open_channel_editor(self):
        window = tk.Toplevel(self.root)
        window.title("SC1TRACK · Channel Setup")
        window.geometry("420x300")
        body = ttk.Frame(window, padding=14)
        body.pack(fill="both", expand=True)
        channel_var = tk.IntVar(value=1)
        volume_var = tk.IntVar(value=255)
        pan_var = tk.IntVar(value=128)
        duty_var = tk.IntVar(value=25)
        def load_channel():
            track = self.project.channels[channel_var.get() - 1]
            volume_var.set(track.volume)
            pan_var.set(track.pan)
            duty_var.set(track.duty)
        ttk.Label(body, text="Channel (1–22)").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Spinbox(body, from_=1, to=22, textvariable=channel_var, width=10, command=load_channel).grid(row=0, column=1, sticky="w")
        ttk.Label(body, text="Volume (0–255)").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Spinbox(body, from_=0, to=255, textvariable=volume_var, width=10).grid(row=1, column=1, sticky="w")
        ttk.Label(body, text="Pan (0 left, 128 center, 255 right)").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Spinbox(body, from_=0, to=255, textvariable=pan_var, width=10).grid(row=2, column=1, sticky="w")
        ttk.Label(body, text="Pulse duty (12, 13, 25, 35)").grid(row=3, column=0, sticky="w", pady=5)
        ttk.Spinbox(body, from_=12, to=35, textvariable=duty_var, width=10).grid(row=3, column=1, sticky="w")
        def apply():
            track = self.project.channels[channel_var.get() - 1]
            track.volume = max(0, min(255, volume_var.get()))
            track.pan = max(0, min(255, pan_var.get()))
            if track.number in (1, 2):
                if duty_var.get() not in (12, 13, 25, 35):
                    self.status.set("Pulse duty must be 12, 13, 25, or 35")
                    return
                track.duty = duty_var.get()
            self.status.set(f"Updated {track.name}")
        ttk.Button(body, text="Apply", command=apply).grid(row=4, column=0, pady=12)
        channel_var.trace_add("write", lambda *args: load_channel())

    def open_master_effects(self):
        window = tk.Toplevel(self.root)
        window.title("SC1TRACK · Master Effects")
        window.geometry("390x250")
        body = ttk.Frame(window, padding=14)
        body.pack(fill="both", expand=True)
        delay_var = tk.IntVar(value=self.project.delay_mix)
        reverb_var = tk.IntVar(value=self.project.reverb_mix)
        chorus_var = tk.IntVar(value=self.project.chorus_mix)
        ttk.Label(body, text="Delay mix (0–255)").grid(row=0, column=0, sticky="w", pady=8)
        ttk.Spinbox(body, from_=0, to=255, textvariable=delay_var, width=9).grid(row=0, column=1, sticky="w")
        ttk.Label(body, text="Reverb mix (0–255)").grid(row=1, column=0, sticky="w", pady=8)
        ttk.Spinbox(body, from_=0, to=255, textvariable=reverb_var, width=9).grid(row=1, column=1, sticky="w")
        ttk.Label(body, text="Chorus mix (0–255)").grid(row=2, column=0, sticky="w", pady=8)
        ttk.Spinbox(body, from_=0, to=255, textvariable=chorus_var, width=9).grid(row=2, column=1, sticky="w")
        def apply():
            try:
                self.project.delay_mix = max(0, min(255, delay_var.get()))
                self.project.reverb_mix = max(0, min(255, reverb_var.get()))
                self.project.chorus_mix = max(0, min(255, chorus_var.get()))
                self.status.set("Master effects updated")
            except tk.TclError:
                self.status.set("Invalid master effect value")
        ttk.Button(body, text="Apply", command=apply).grid(row=3, column=0, columnspan=2, pady=14)

    def open_automation_editor(self):
        window = tk.Toplevel(self.root)
        window.title("SC1TRACK · Channel Automation")
        window.geometry("420x280")
        body = ttk.Frame(window, padding=14)
        body.pack(fill="both", expand=True)
        channel_var = tk.IntVar(value=1)
        step_var = tk.IntVar(value=0)
        volume_var = tk.IntVar(value=255)
        pan_var = tk.IntVar(value=128)
        ttk.Label(body, text="Channel (1–22)").grid(row=0, column=0, sticky="w", pady=5)
        ttk.Spinbox(body, from_=1, to=22, textvariable=channel_var, width=10).grid(row=0, column=1, sticky="w")
        ttk.Label(body, text="Step (0–63)").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Spinbox(body, from_=0, to=self.project.pattern_length - 1, textvariable=step_var, width=10).grid(row=1, column=1, sticky="w")
        ttk.Label(body, text="Volume (0–255)").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Spinbox(body, from_=0, to=255, textvariable=volume_var, width=10).grid(row=2, column=1, sticky="w")
        ttk.Label(body, text="Pan (0 left, 128 center, 255 right)").grid(row=3, column=0, sticky="w", pady=5)
        ttk.Spinbox(body, from_=0, to=255, textvariable=pan_var, width=10).grid(row=3, column=1, sticky="w")
        def apply():
            track = self.project.channels[channel_var.get() - 1]
            track.automation[step_var.get()] = {"volume": volume_var.get(), "pan": pan_var.get()}
            self.status.set(f"Automation set on {track.name}, step {step_var.get()}")
        def clear():
            track = self.project.channels[channel_var.get() - 1]
            track.automation.pop(step_var.get(), None)
            self.status.set(f"Automation cleared on {track.name}, step {step_var.get()}")
        ttk.Button(body, text="Apply", command=apply).grid(row=4, column=0, pady=12)
        ttk.Button(body, text="Clear step", command=clear).grid(row=4, column=1, pady=12)

    def play_song(self):
        self._start_playback()

    def record_wav(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".wav",
            filetypes=[("Wave audio", "*.wav")],
        )
        if path:
            self._start_playback(record_path=path)

    def _start_playback(self, record_path=None):
        try:
            from .audio_output import WindowsAudioOutput
            self.update_tempo()
            if self.instrument_editor is not None and self.instrument_editor.window.winfo_exists():
                self.instrument_editor.apply_changes()
            self.stop_song()
            renderer = SongRenderer(self.project)
            frames = renderer.effects.process(renderer.render())
            self.audio_output = WindowsAudioOutput()
            self.audio_output.play(frames, record_path=record_path)
            if record_path:
                self.status.set(f"Playing and recording to {Path(record_path).name}")
            else:
                self.status.set("Playing through Windows audio output")
            self.root.after(100, self._check_playback, self.audio_output)
        except Exception as error:
            messagebox.showerror("Playback failed", str(error))

    def _check_playback(self, output):
        if self.audio_output is not output:
            return
        if output.error is not None:
            error = output.error
            self.stop_song()
            messagebox.showerror("Playback failed", str(error))
            return
        if output.finished_event.is_set():
            self.audio_output = None
            self.status.set("Playback complete")
            return
        self.root.after(100, self._check_playback, output)

    def stop_song(self):
        if self.audio_output is not None:
            self.audio_output.stop()
            self.audio_output = None
        self.status.set("Stopped")

    def close_app(self):
        self.stop_song()
        self.root.destroy()

    def update_tempo(self):
        try:
            self.project.tempo = max(20, min(300, self.tempo.get()))
        except tk.TclError:
            self.status.set("Invalid tempo")

    def new_project(self):
        if messagebox.askyesno("New project", "Create a new SC1TRACK project? Unsaved changes will be lost."):
            self._clear_history()
            if self.instrument_editor is not None and self.instrument_editor.window.winfo_exists():
                self.instrument_editor.window.destroy()
                self.instrument_editor = None
            self.stop_song()
            self.project = Project.new()
            self.current_page = 0
            self.pattern_length_value.set(self.project.pattern_length)
            self._refresh_arrangement_label()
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
            loaded_project = Project.load(path)
            self.stop_song()
            if self.instrument_editor is not None and self.instrument_editor.window.winfo_exists():
                self.instrument_editor.window.destroy()
                self.instrument_editor = None
            self.project = loaded_project
            self.tempo.set(self.project.tempo)
            self.pattern_length_value.set(self.project.pattern_length)
            self.current_page = 0
            self._refresh_arrangement_label()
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
