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


@dataclass
class Project:
    title: str = "Untitled SC1 Song"
    tempo: int = 120
    pattern_length: int = 64
    page_size: int = 16
    channels: list[ChannelTrack] = field(default_factory=list)
    instruments: list[Instrument] = field(default_factory=lambda: [Instrument()])

    @classmethod
    def new(cls):
        channels = []
        for number, name in CHANNEL_NAMES.items():
            channels.append(ChannelTrack(number=number, name=name))
        return cls(channels=channels)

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

    def to_dict(self):
        return asdict(self)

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
        )
        project.channels = []
        for item in data.get("channels", []):
            events = {
                int(step): NoteEvent(**event)
                for step, event in item.get("events", {}).items()
            }
            project.channels.append(
                ChannelTrack(
                    number=int(item["number"]),
                    name=item["name"],
                    volume=int(item.get("volume", 255)),
                    pan=int(item.get("pan", 128)),
                    duty=int(item.get("duty", 25)),
                    events=events,
                )
            )
        if len(project.channels) != 22:
            raise ValueError("SC1TRACK project must contain exactly 22 channel tracks")
        if not 20 <= project.tempo <= 300:
            raise ValueError("Tempo must be between 20 and 300 BPM")
        if not 1 <= project.pattern_length <= 256:
            raise ValueError("Pattern length must be between 1 and 256 steps")
        return project
