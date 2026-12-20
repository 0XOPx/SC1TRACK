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
