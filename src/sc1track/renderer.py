import os
import tempfile
import wave
from pathlib import Path

from moonlight_sc1 import SC1

from .model import Project
from .effects import StereoEffects


OUTPUT_RATE = 32000


def midi_frequency(note):
    return round(440 * (2 ** ((note - 69) / 12)))


class SongRenderer:
    def __init__(self, project: Project):
        project.validate()
        self.project = project
        self.chip = SC1()
        self.chip.set_output_mode("stereo")
        self.modulations = {}
        self._configure_channels()
        self.effects = StereoEffects(project.delay_mix, project.reverb_mix, project.chorus_mix)

    def _configure_channels(self):
        for track in self.project.channels:
            channel = self.chip.channel(track.number)
            channel.set_volume(track.volume)
            channel.set_pan(track.pan)
            if track.number in (1, 2):
                channel.set_duty(track.duty)
            if 7 <= track.number <= 12 and track.pcm_samples:
                channel_number = track.number
                self.chip.load_pcm(
                    channel_number,
                    track.pcm_samples,
                    track.pcm_sample_rate,
                    track.pcm_loop,
                    track.pcm_loop_start,
                    track.pcm_loop_end or len(track.pcm_samples),
                )
                channel.enabled = False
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
            self.chip.channel(number).stop()

    def _start_event(self, track, event):
        number = track.number
        channel = self.chip.channel(number)
        volume = max(0, min(255, event.volume))
        pitch = max(-127, min(127, event.effect_value)) if event.effect == "pitch" else 0
        if event.effect == "volume":
            volume = max(0, min(255, event.effect_value))
        if event.effect == "pan":
            channel.set_pan(max(0, min(255, event.effect_value)))
        else:
            channel.set_pan(track.pan)
        channel.set_volume(track.volume * volume // 255)
        if event.effect in ("vibrato", "tremolo", "arpeggio") and event.note is not None:
            self.modulations[number] = {"kind": event.effect, "value": max(0, min(255, event.effect_value)), "note": event.note, "volume": track.volume * volume // 255, "phase": 0}
        else:
            self.modulations.pop(number, None)
        if 7 <= number <= 12:
            if event.note is None:
                channel.stop()
            else:
                channel.stop()
                channel.play()
            return
        if 13 <= number <= 16:
            channel.enabled = True
            return
        if event.note is None:
            self.modulations.pop(number, None)
            self._stop_channel(number)
            return
        frequency = midi_frequency(max(0, min(127, event.note + pitch)))
        if 17 <= number <= 22:
            self._configure_fm_voice(number, event.instrument)
            self.chip.fm_note_on(number, frequency)
            return
        channel.set_frequency(frequency)
        channel.enabled = True

    def _apply_modulations(self, step_frames):
        period = max(24, step_frames // 2)
        for number, state in tuple(self.modulations.items()):
            phase = state["phase"] % period
            kind = state["kind"]
            value = state["value"]
            note = state["note"]
            if kind == "vibrato":
                half = max(1, period // 2)
                triangle = phase if phase < half else period - phase
                offset = (triangle * 2 * value // max(1, half) - value) * 12 // 255
                frequency = midi_frequency(max(0, min(127, note + offset)))
                if number >= 17:
                    self.chip.fm_channel(number).set_frequency(frequency)
                else:
                    self.chip.channel(number).set_frequency(frequency)
            elif kind == "arpeggio":
                segment = phase * 3 // period
                offset = (0, value * 12 // 255, value * 24 // 255)[min(2, segment)]
                frequency = midi_frequency(max(0, min(127, note + offset)))
                if number >= 17:
                    self.chip.fm_channel(number).set_frequency(frequency)
                else:
                    self.chip.channel(number).set_frequency(frequency)
            elif kind == "tremolo":
                half = max(1, period // 2)
                triangle = phase if phase < half else period - phase
                amount = triangle * value // max(1, half)
                attenuation = max(0, 255 - amount)
                self.chip.channel(number).set_volume(state["volume"] * attenuation // 255)
            state["phase"] += 1

    def _render_pattern(self, pattern_index):
        step_frames = OUTPUT_RATE * 60 // (self.project.tempo * 4)
        pattern = self.project.pattern_data[pattern_index]
        for step in range(self.project.pattern_length):
            output = []
            for track in self.project.channels:
                channel = self.chip.channel(track.number)
                channel.set_volume(track.volume)
                channel.set_pan(track.pan)
                automation = track.automation.get(step, {})
                if "volume" in automation:
                    channel.set_volume(max(0, min(255, automation["volume"])))
                if "pan" in automation:
                    channel.set_pan(max(0, min(255, automation["pan"])))
                if 13 <= track.number <= 16:
                    channel.enabled = False
                event = pattern[track.number - 1].get(step)
                if event is not None:
                    self._start_event(track, event)
            for _ in range(step_frames):
                self._apply_modulations(step_frames)
                output.extend(self.chip.render(1))
            yield output

    def render_chunks(self, repeats=1):
        self.project.store_pattern()
        repeat_count = max(1, int(repeats))
        for _ in range(repeat_count):
            for pattern_index in self.project.song_order:
                yield from self._render_pattern(pattern_index)

    def render(self, repeats=1):
        return [frame for chunk in self.render_chunks(repeats) for frame in chunk]

    def export_wav(self, path: str | Path, repeats=1):
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{destination.name}.",
            suffix=".tmp",
            dir=destination.parent,
        )
        os.close(descriptor)
        temporary_path = Path(temporary_name)
        try:
            with wave.open(str(temporary_path), "wb") as output:
                output.setnchannels(2)
                output.setsampwidth(2)
                output.setframerate(OUTPUT_RATE)
                for chunk in self.render_chunks(repeats):
                    for left, right in self.effects.process(chunk):
                        output.writeframesraw(
                            int(left).to_bytes(2, "little", signed=True)
                            + int(right).to_bytes(2, "little", signed=True)
                        )
            os.replace(temporary_path, destination)
        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise
        return destination
