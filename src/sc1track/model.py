from copy import deepcopy
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path


CHANNEL_NAMES = {
    1: "Pulse 1",
    2: "Pulse 2",
    3: "Triangle 1",
    4: "Triangle 2",
    5: "Sawtooth 1",
    6: "Sawtooth 2",
    7: "PCM 1",
    8: "PCM 2",
    9: "PCM 3",
    10: "PCM 4",
    11: "PCM 5",
    12: "PCM 6",
    13: "Noise 1",
    14: "Noise 2",
    15: "Noise 3",
    16: "Noise 4",
    17: "FM 1",
    18: "FM 2",
    19: "FM 3",
    20: "FM 4",
    21: "FM 5",
    22: "FM 6",
}


@dataclass
class NoteEvent:
    note: int | None = 60
    instrument: int = 0
    volume: int = 255
    effect: str = ""
    effect_value: int = 0


@dataclass
class Instrument:
    name: str = "Default FM"
    algorithm: int = 7
    multipliers: list[int] = field(default_factory=lambda: [100, 100, 100, 100])
    detunes: list[int] = field(default_factory=lambda: [0, 0, 0, 0])
    operator_levels: list[int] = field(default_factory=lambda: [220, 220, 220, 220])
    attack_frames: int = 160
    decay_frames: int = 1200
    sustain_level: int = 190
    release_frames: int = 1200
    operator_attack_frames: list[int] = field(default_factory=lambda: [160, 160, 160, 160])
    operator_decay_frames: list[int] = field(default_factory=lambda: [1200, 1200, 1200, 1200])
    operator_sustain_levels: list[int] = field(default_factory=lambda: [190, 190, 190, 190])
    operator_release_frames: list[int] = field(default_factory=lambda: [1200, 1200, 1200, 1200])


@dataclass
class ChannelTrack:
    number: int
    name: str
    volume: int = 255
    pan: int = 128
    duty: int = 25
    events: dict[int, NoteEvent] = field(default_factory=dict)
    pcm_samples: list[int] = field(default_factory=list)
    pcm_sample_rate: int = 32000
    pcm_loop: bool = False
    pcm_loop_start: int = 0
    pcm_loop_end: int = 0
    automation: dict[int, dict[str, int]] = field(default_factory=dict)


@dataclass
class Project:
    title: str = "Untitled SC1 Song"
    tempo: int = 120
    pattern_length: int = 64
    page_size: int = 16
    channels: list[ChannelTrack] = field(default_factory=list)
    instruments: list[Instrument] = field(default_factory=lambda: [Instrument()])
    pattern_names: list[str] = field(default_factory=lambda: ["Pattern 01"])
    pattern_data: list[list[dict[int, NoteEvent]]] = field(default_factory=list)
    current_pattern: int = 0
    song_order: list[int] = field(default_factory=lambda: [0])
    delay_mix: int = 0
    reverb_mix: int = 0
    chorus_mix: int = 0

    @classmethod
    def new(cls):
        channels = [ChannelTrack(number=number, name=name) for number, name in CHANNEL_NAMES.items()]
        project = cls(channels=channels)
        project.pattern_data = [[{} for _ in range(22)]]
        return project

    def store_pattern(self):
        if not self.pattern_data:
            self.pattern_data = [[{} for _ in range(22)]]
        self.pattern_data[self.current_pattern] = [deepcopy(track.events) for track in self.channels]

    def select_pattern(self, index: int):
        self.store_pattern()
        if not 0 <= index < len(self.pattern_names):
            raise IndexError("Pattern index is out of range")
        self.current_pattern = index
        for track, events in zip(self.channels, self.pattern_data[index]):
            track.events = deepcopy(events)

    def add_pattern(self, name: str | None = None, duplicate: bool = False):
        self.store_pattern()
        source = self.pattern_data[self.current_pattern] if duplicate else [{} for _ in range(22)]
        self.pattern_data.append(deepcopy(source))
        self.pattern_names.append(name or f"Pattern {len(self.pattern_names) + 1:02}")
        self.current_pattern = len(self.pattern_names) - 1
        for track, events in zip(self.channels, self.pattern_data[self.current_pattern]):
            track.events = deepcopy(events)
        return self.current_pattern

    def delete_pattern(self, index: int | None = None):
        if len(self.pattern_names) <= 1:
            raise ValueError("A project must contain at least one pattern")
        self.store_pattern()
        target = self.current_pattern if index is None else index
        if not 0 <= target < len(self.pattern_names):
            raise IndexError("Pattern index is out of range")
        previous_current = self.current_pattern
        del self.pattern_names[target]
        del self.pattern_data[target]
        self.song_order = [item - 1 if item > target else item for item in self.song_order if item != target]
        if not self.song_order:
            self.song_order = [0]
        if previous_current > target:
            self.current_pattern = previous_current - 1
        elif previous_current == target:
            self.current_pattern = min(target, len(self.pattern_names) - 1)
        else:
            self.current_pattern = previous_current
        for track, events in zip(self.channels, self.pattern_data[self.current_pattern]):
            track.events = deepcopy(events)

    def add_to_song_order(self, pattern_index: int | None = None):
        self.store_pattern()
        index = self.current_pattern if pattern_index is None else pattern_index
        if not 0 <= index < len(self.pattern_names):
            raise IndexError("Pattern index is out of range")
        self.song_order.append(index)

    def remove_from_song_order(self):
        if len(self.song_order) > 1:
            self.song_order.pop()

    def set_event(self, channel_number: int, step: int, event: NoteEvent | None):
        if not 1 <= channel_number <= 22:
            raise ValueError("Channel number must be between 1 and 22")
        if not 0 <= step < self.pattern_length:
            raise ValueError("Step is outside the pattern")
        track = self.channels[channel_number - 1]
        if event is None:
            track.events.pop(step, None)
        else:
            track.events[step] = event
        self.store_pattern()

    def to_dict(self):
        self.store_pattern()
        data = asdict(self)
        return data

    def save(self, path: str | Path):
        Path(path).write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        project = cls(
            title=data.get("title", "Untitled SC1 Song"),
            tempo=int(data.get("tempo", 120)),
            pattern_length=int(data.get("pattern_length", 64)),
            page_size=int(data.get("page_size", 16)),
            instruments=[Instrument(**item) for item in data.get("instruments", [{}])],
            pattern_names=list(data.get("pattern_names", ["Pattern 01"])),
            current_pattern=int(data.get("current_pattern", 0)),
            song_order=[int(item) for item in data.get("song_order", [0])],
            delay_mix=int(data.get("delay_mix", 0)),
            reverb_mix=int(data.get("reverb_mix", 0)),
            chorus_mix=int(data.get("chorus_mix", 0)),
        )
        project.channels = []
        for item in data.get("channels", []):
            events = {int(step): NoteEvent(**event) for step, event in item.get("events", {}).items()}
            automation = {
                int(step): {str(key): int(value) for key, value in values.items()}
                for step, values in item.get("automation", {}).items()
            }
            project.channels.append(
                ChannelTrack(
                    number=int(item["number"]),
                    name=item["name"],
                    volume=int(item.get("volume", 255)),
                    pan=int(item.get("pan", 128)),
                    duty=int(item.get("duty", 25)),
                    events=events,
                    pcm_samples=[int(value) for value in item.get("pcm_samples", [])],
                    pcm_sample_rate=int(item.get("pcm_sample_rate", 32000)),
                    pcm_loop=bool(item.get("pcm_loop", False)),
                    pcm_loop_start=int(item.get("pcm_loop_start", 0)),
                    pcm_loop_end=int(item.get("pcm_loop_end", 0)),
                    automation=automation,
                )
            )
        if len(project.channels) != 22:
            raise ValueError("SC1TRACK project must contain exactly 22 channel tracks")
        if [track.number for track in project.channels] != list(range(1, 23)):
            raise ValueError("Channel tracks must be ordered from 1 through 22")
        if not project.instruments:
            raise ValueError("A project must contain at least one FM instrument")
        for track in project.channels:
            if not 0 <= track.volume <= 255 or not 0 <= track.pan <= 255:
                raise ValueError(f"Invalid volume or pan on channel {track.number}")
            if track.number in (1, 2) and track.duty not in (12, 13, 25, 35):
                raise ValueError(f"Invalid pulse duty on channel {track.number}")
            if track.pcm_samples:
                if not 8000 <= track.pcm_sample_rate <= 32000:
                    raise ValueError(f"Invalid PCM sample rate on channel {track.number}")
                if any(sample < -32768 or sample > 32767 for sample in track.pcm_samples):
                    raise ValueError(f"Invalid PCM sample data on channel {track.number}")
                end = track.pcm_loop_end or len(track.pcm_samples)
                if not 0 <= track.pcm_loop_start <= end <= len(track.pcm_samples):
                    raise ValueError(f"Invalid PCM loop boundaries on channel {track.number}")
        raw_patterns = data.get("pattern_data")
        if raw_patterns:
            project.pattern_data = []
            for pattern in raw_patterns:
                project.pattern_data.append([
                    {int(step): NoteEvent(**event) for step, event in channel_events.items()}
                    for channel_events in pattern
                ])
        else:
            project.pattern_data = [[deepcopy(track.events) for track in project.channels]]
            project.pattern_names = ["Pattern 01"]
            project.current_pattern = 0
            project.song_order = [0]
        if not project.pattern_data or len(project.pattern_data) != len(project.pattern_names):
            raise ValueError("Pattern metadata does not match pattern data")
        if any(len(pattern) != 22 for pattern in project.pattern_data):
            raise ValueError("Every pattern must contain exactly 22 channel tracks")
        if any(not 0 <= value <= 255 for value in (project.delay_mix, project.reverb_mix, project.chorus_mix)):
            raise ValueError("Master effect levels must be between 0 and 255")
        if not 20 <= project.tempo <= 300:
            raise ValueError("Tempo must be between 20 and 300 BPM")
        if not 1 <= project.pattern_length <= 256:
            raise ValueError("Pattern length must be between 1 and 256 steps")
        if not 0 <= project.current_pattern < len(project.pattern_names):
            raise ValueError("Current pattern index is invalid")
        if not project.song_order or any(not 0 <= index < len(project.pattern_names) for index in project.song_order):
            raise ValueError("Song arrangement contains an invalid pattern index")
        for track, events in zip(project.channels, project.pattern_data[project.current_pattern]):
            track.events = deepcopy(events)
        return project
