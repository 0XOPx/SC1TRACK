import wave
from pathlib import Path

from moonlight_sc1 import SC1

from .model import Project


OUTPUT_RATE = 32000


def midi_frequency(note):
    return round(440 * (2 ** ((note - 69) / 12)))


class SongRenderer:
    def __init__(self, project: Project):
        self.project = project
        self.chip = SC1()
        self.chip.set_output_mode("stereo")
        self._configure_channels()

    def _configure_channels(self):
        for track in self.project.channels:
            channel = self.chip.channel(track.number)
            channel.set_volume(track.volume)
            channel.set_pan(track.pan)
            if track.number in (1, 2):
                channel.set_duty(track.duty)
        for number in range(17, 23):
            self._configure_fm_voice(number, 0)

    def _configure_fm_voice(self, number, instrument_index):
        if not self.project.instruments:
            return
        index = max(0, min(len(self.project.instruments) - 1, int(instrument_index)))
        instrument = self.project.instruments[index]
        voice = self.chip.fm_channel(number)
        voice.set_algorithm(instrument.algorithm)
        for operator_index, operator in enumerate(voice.operators):
            operator.set_multiplier(instrument.multipliers[operator_index])
            operator.set_detune(instrument.detunes[operator_index])
            operator.set_output_level(instrument.operator_levels[operator_index])
            operator.envelope.configure(
                attack_frames=instrument.operator_attack_frames[operator_index],
                decay_frames=instrument.operator_decay_frames[operator_index],
                sustain_level=instrument.operator_sustain_levels[operator_index],
                release_frames=instrument.operator_release_frames[operator_index],
            )

    def _stop_channel(self, number):
        if 17 <= number <= 22:
            self.chip.fm_note_off(number)
        else:
            self.chip.channel(number).enabled = False

    def _start_event(self, track, event):
        number = track.number
        if 7 <= number <= 12:
            return
        if 13 <= number <= 16:
            self.chip.channel(number).enabled = True
            return
        if event.note is None:
            self._stop_channel(number)
            return
        if 17 <= number <= 22:
            self._configure_fm_voice(number, event.instrument)
            self.chip.fm_note_on(number, midi_frequency(event.note))
            return
        channel = self.chip.channel(number)
        channel.set_frequency(midi_frequency(event.note))
        channel.enabled = True

    def render(self, repeats=1):
        step_frames = OUTPUT_RATE * 60 // (self.project.tempo * 4)
        output = []
        for repeat in range(repeats):
            for step in range(self.project.pattern_length):
                for track in self.project.channels:
                    event = track.events.get(step)
                    if event is not None:
                        self._start_event(track, event)
                output.extend(self.chip.render(step_frames))
        return output

    def export_wav(self, path: str | Path, repeats=1):
        frames = self.render(repeats)
        with wave.open(str(path), "wb") as output:
            output.setnchannels(2)
            output.setsampwidth(2)
            output.setframerate(OUTPUT_RATE)
            for left, right in frames:
                output.writeframesraw(
                    int(left).to_bytes(2, "little", signed=True)
                    + int(right).to_bytes(2, "little", signed=True)
                )
        return Path(path)
