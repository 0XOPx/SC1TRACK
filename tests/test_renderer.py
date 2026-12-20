import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from sc1track.model import NoteEvent, Project
from sc1track.renderer import SongRenderer
from sc1track.effects import StereoEffects


class RendererTests(unittest.TestCase):
    def test_renderer_outputs_stereo_frames(self):
        project = Project.new()
        project.pattern_length = 1
        project.set_event(1, 0, NoteEvent(note=60))
        frames = SongRenderer(project).render()
        self.assertEqual(len(frames), 4000)
        self.assertEqual(len(frames[0]), 2)
        self.assertTrue(all(isinstance(value, int) for frame in frames for value in frame))

    def test_song_order_renders_each_arrangement_entry(self):
        project = Project.new()
        project.pattern_length = 1
        project.song_order = [0, 0, 0]
        frames = SongRenderer(project).render()
        self.assertEqual(len(frames), 12000)

    def test_pcm_sample_channel_is_rendered(self):
        project = Project.new()
        project.pattern_length = 1
        track = project.channels[6]
        track.pcm_samples = [12000] * 5000
        track.pcm_sample_rate = 32000
        project.set_event(7, 0, NoteEvent(note=60))
        frames = SongRenderer(project).render()
        self.assertEqual(len(frames), 4000)
        self.assertTrue(any(left or right for left, right in frames))

    def test_event_pitch_pan_and_volume_effects_render(self):
        project = Project.new()
        project.pattern_length = 2
        project.set_event(1, 0, NoteEvent(note=60, effect="pitch", effect_value=5))
        project.set_event(2, 0, NoteEvent(note=64, effect="pan", effect_value=230))
        project.set_event(3, 1, NoteEvent(note=67, effect="volume", effect_value=128))
        frames = SongRenderer(project).render()
        self.assertEqual(len(frames), 8000)
        self.assertTrue(any(left or right for left, right in frames))

    def test_vibrato_tremolo_and_arpeggio_events_render(self):
        for effect in ("vibrato", "tremolo", "arpeggio"):
            project = Project.new()
            project.pattern_length = 1
            project.set_event(1, 0, NoteEvent(note=60, effect=effect, effect_value=96))
            frames = SongRenderer(project).render()
            self.assertEqual(len(frames), 4000)
            self.assertTrue(any(left or right for left, right in frames))

    def test_master_effects_process_stereo_audio(self):
        source = [(12000, -12000)] + [(0, 0)] * 9000
        for settings in ({"delay_mix": 180}, {"reverb_mix": 180}, {"chorus_mix": 180}):
            output = StereoEffects(**settings).process(source)
            self.assertEqual(len(output), len(source))
            self.assertNotEqual(output, source)

    def test_render_chunks_yield_one_pattern_step_at_a_time(self):
        project = Project.new()
        project.pattern_length = 3
        chunks = list(SongRenderer(project).render_chunks())
        self.assertEqual(len(chunks), 3)
        self.assertEqual([len(chunk) for chunk in chunks], [4000, 4000, 4000])

    def test_wav_export_creates_valid_stereo_file(self):
        project = Project.new()
        project.pattern_length = 1
        project.set_event(1, 0, NoteEvent(note=60))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "song.wav"
            result = SongRenderer(project).export_wav(path)
            self.assertEqual(result, path)
            with wave.open(str(path), "rb") as exported:
                self.assertEqual(exported.getnchannels(), 2)
                self.assertEqual(exported.getsampwidth(), 2)
                self.assertEqual(exported.getframerate(), 32000)
                self.assertEqual(exported.getnframes(), 4000)

    def test_failed_wav_export_preserves_existing_file(self):
        project = Project.new()
        renderer = SongRenderer(project)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "existing.wav"
            path.write_bytes(b"original")
            with patch.object(renderer, "render_chunks", side_effect=RuntimeError("render failed")):
                with self.assertRaises(RuntimeError):
                    renderer.export_wav(path)
            self.assertEqual(path.read_bytes(), b"original")
            self.assertEqual(list(Path(directory).glob(".existing.wav.*.tmp")), [])

    def test_renderer_rejects_invalid_project(self):
        project = Project.new()
        project.tempo = 0
        with self.assertRaises(ValueError):
            SongRenderer(project)

    def test_fm_channel_is_rendered(self):
        project = Project.new()
        project.pattern_length = 1
        project.set_event(17, 0, NoteEvent(note=69))
        frames = SongRenderer(project).render()
        self.assertEqual(len(frames), 4000)
        self.assertTrue(any(left or right for left, right in frames))


if __name__ == "__main__":
    unittest.main()
