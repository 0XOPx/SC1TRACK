import tempfile
import unittest
from pathlib import Path

from sc1track.model import Instrument, NoteEvent, Project


class ProjectTests(unittest.TestCase):
    def test_new_project_has_twenty_two_channels(self):
        project = Project.new()
        self.assertEqual(len(project.channels), 22)
        self.assertEqual(project.channels[16].name, "FM 1")
        self.assertEqual(project.channels[21].name, "FM 6")

    def test_event_insert_and_remove(self):
        project = Project.new()
        project.set_event(17, 12, NoteEvent(note=69))
        self.assertEqual(project.channels[16].events[12].note, 69)
        project.set_event(17, 12, None)
        self.assertNotIn(12, project.channels[16].events)

    def test_instruments_and_event_assignment_round_trip(self):
        project = Project.new()
        project.instruments.append(Instrument(name="Bright FM", algorithm=3))
        project.set_event(17, 4, NoteEvent(note=72, instrument=1))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "instruments.sc1t"
            project.save(path)
            loaded = Project.load(path)
        self.assertEqual(loaded.instruments[1].name, "Bright FM")
        self.assertEqual(loaded.instruments[1].algorithm, 3)
        loaded.instruments[1].operator_attack_frames = [10, 20, 30, 40]
        loaded.instruments[1].operator_sustain_levels = [80, 100, 120, 140]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "operator_envelopes.sc1t"
            loaded.save(path)
            loaded = Project.load(path)
        self.assertEqual(loaded.instruments[1].operator_attack_frames, [10, 20, 30, 40])
        self.assertEqual(loaded.instruments[1].operator_sustain_levels, [80, 100, 120, 140])
        self.assertEqual(loaded.channels[16].events[4].instrument, 1)

    def test_pattern_bank_and_song_order(self):
        project = Project.new()
        project.set_event(1, 0, NoteEvent(note=60))
        project.add_pattern(name="Verse", duplicate=True)
        self.assertEqual(project.channels[0].events[0].note, 60)
        project.set_event(1, 0, NoteEvent(note=64))
        project.add_pattern(name="Chorus")
        self.assertNotIn(0, project.channels[0].events)
        project.add_to_song_order()
        self.assertEqual(project.song_order, [0, 2])
        project.select_pattern(0)
        self.assertEqual(project.channels[0].events[0].note, 60)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arrangement.sc1t"
            project.save(path)
            loaded = Project.load(path)
        self.assertEqual(loaded.pattern_names, ["Pattern 01", "Verse", "Chorus"])
        self.assertEqual(loaded.song_order, [0, 2])
        loaded.select_pattern(1)
        self.assertEqual(loaded.channels[0].events[0].note, 64)
        loaded.select_pattern(2)
        self.assertNotIn(0, loaded.channels[0].events)

    def test_deleting_an_earlier_pattern_preserves_selection(self):
        project = Project.new()
        project.set_event(1, 0, NoteEvent(note=60))
        project.add_pattern(name="Second")
        project.set_event(1, 0, NoteEvent(note=64))
        project.add_pattern(name="Third")
        project.set_event(1, 0, NoteEvent(note=67))
        project.delete_pattern(0)
        self.assertEqual(project.current_pattern, 1)
        self.assertEqual(project.pattern_names, ["Second", "Third"])
        self.assertEqual(project.channels[0].events[0].note, 67)

    def test_pcm_sample_metadata_round_trip(self):
        project = Project.new()
        track = project.channels[6]
        track.pcm_samples = [-32768, -1, 0, 1, 32767]
        track.pcm_sample_rate = 22050
        track.pcm_loop = True
        track.pcm_loop_end = 5
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pcm.sc1t"
            project.save(path)
            loaded = Project.load(path)
        self.assertEqual(loaded.channels[6].pcm_samples, [-32768, -1, 0, 1, 32767])
        self.assertEqual(loaded.channels[6].pcm_sample_rate, 22050)
        self.assertTrue(loaded.channels[6].pcm_loop)

    def test_event_effect_round_trip(self):
        project = Project.new()
        project.set_event(1, 0, NoteEvent(note=60, effect="pitch", effect_value=7))
        project.set_event(2, 1, NoteEvent(note=64, effect="pan", effect_value=220))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "effects.sc1t"
            project.save(path)
            loaded = Project.load(path)
        self.assertEqual(loaded.channels[0].events[0].effect, "pitch")
        self.assertEqual(loaded.channels[0].events[0].effect_value, 7)
        self.assertEqual(loaded.channels[1].events[1].effect, "pan")
        self.assertEqual(loaded.channels[1].events[1].effect_value, 220)

    def test_master_effect_settings_round_trip(self):
        project = Project.new()
        project.delay_mix = 64
        project.reverb_mix = 128
        project.chorus_mix = 192
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "master_fx.sc1t"
            project.save(path)
            loaded = Project.load(path)
        self.assertEqual((loaded.delay_mix, loaded.reverb_mix, loaded.chorus_mix), (64, 128, 192))

    def test_invalid_event_is_rejected_before_save(self):
        project = Project.new()
        project.set_event(1, 0, NoteEvent(note=200))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.sc1t"
            with self.assertRaises(ValueError):
                project.save(path)
            self.assertFalse(path.exists())

    def test_failed_save_keeps_existing_project_file(self):
        project = Project.new()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "existing.sc1t"
            project.save(path)
            original = path.read_text(encoding="utf-8")
            project.set_event(1, 0, NoteEvent(note=200))
            with self.assertRaises(ValueError):
                project.save(path)
            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_invalid_instrument_assignment_is_rejected(self):
        project = Project.new()
        project.set_event(17, 0, NoteEvent(note=60, instrument=3))
        with self.assertRaises(ValueError):
            project.validate()

    def test_invalid_event_in_project_file_is_rejected(self):
        project = Project.new()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "corrupt.sc1t"
            project.save(path)
            data = __import__("json").loads(path.read_text(encoding="utf-8"))
            data["pattern_data"][0][0]["0"] = {"note": 200, "instrument": 0, "volume": 255, "effect": "", "effect_value": 0}
            path.write_text(__import__("json").dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                Project.load(path)

    def test_invalid_automation_is_rejected(self):
        project = Project.new()
        project.channels[0].automation[0] = {"volume": 300}
        with self.assertRaises(ValueError):
            project.validate()

    def test_project_round_trip(self):
        project = Project.new()
        project.title = "Test Tune"
        project.tempo = 145
        project.set_event(1, 0, NoteEvent(note=60))
        project.set_event(22, 8, NoteEvent(note=72))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.sc1t"
            project.save(path)
            loaded = Project.load(path)
        self.assertEqual(loaded.title, "Test Tune")
        self.assertEqual(loaded.tempo, 145)
        self.assertEqual(loaded.channels[0].events[0].note, 60)
        self.assertEqual(loaded.channels[21].events[8].note, 72)


if __name__ == "__main__":
    unittest.main()
