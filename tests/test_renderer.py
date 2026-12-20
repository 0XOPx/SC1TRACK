import unittest

from sc1track.model import NoteEvent, Project
from sc1track.renderer import SongRenderer


class RendererTests(unittest.TestCase):
    def test_renderer_outputs_stereo_frames(self):
        project = Project.new()
        project.pattern_length = 1
        project.set_event(1, 0, NoteEvent(note=60))
        frames = SongRenderer(project).render()
        self.assertEqual(len(frames), 4000)
        self.assertEqual(len(frames[0]), 2)
        self.assertTrue(all(isinstance(value, int) for frame in frames for value in frame))

    def test_fm_channel_is_rendered(self):
        project = Project.new()
        project.pattern_length = 1
        project.set_event(17, 0, NoteEvent(note=69))
        frames = SongRenderer(project).render()
        self.assertEqual(len(frames), 4000)
        self.assertTrue(any(left or right for left, right in frames))


if __name__ == "__main__":
    unittest.main()
