import unittest

from sc1track.app import SC1TrackApp
from sc1track.model import NoteEvent, Project


class Value:
    def __init__(self, value=None):
        self.value = value

    def set(self, value):
        self.value = value


class PatternHistoryTests(unittest.TestCase):
    def make_app(self):
        app = SC1TrackApp.__new__(SC1TrackApp)
        app.project = Project.new()
        app.current_page = 0
        app.undo_stack = []
        app.redo_stack = []
        app.history_limit = 200
        app.pattern_clipboard = None
        app.status = Value()
        app._refresh_grid = lambda: None
        app._refresh_arrangement_label = lambda: None
        return app

    def test_undo_and_redo_restore_pattern_events(self):
        app = self.make_app()
        app._record_pattern_edit()
        app.project.set_event(1, 0, NoteEvent(note=64))
        app.undo()
        self.assertNotIn(0, app.project.channels[0].events)
        app.redo()
        self.assertEqual(app.project.channels[0].events[0].note, 64)

    def test_new_edit_clears_redo_history(self):
        app = self.make_app()
        app._record_pattern_edit()
        app.project.set_event(1, 0, NoteEvent(note=64))
        app.undo()
        app._record_pattern_edit()
        app.project.set_event(1, 1, NoteEvent(note=65))
        self.assertEqual(app.redo_stack, [])

    def test_copy_and_paste_pattern(self):
        app = self.make_app()
        app.project.set_event(1, 0, NoteEvent(note=67))
        app.copy_pattern()
        app.project.add_pattern()
        app.paste_pattern()
        self.assertEqual(app.project.channels[0].events[0].note, 67)

    def test_paste_can_be_undone(self):
        app = self.make_app()
        app.project.set_event(1, 0, NoteEvent(note=67))
        app.copy_pattern()
        app.project.add_pattern()
        app.paste_pattern()
        app.undo()
        self.assertNotIn(0, app.project.channels[0].events)

    def test_paste_without_copy_does_nothing(self):
        app = self.make_app()
        app.paste_pattern()
        self.assertEqual(app.project.channels[0].events, {})
        self.assertEqual(app.undo_stack, [])

    def test_history_is_limited(self):
        app = self.make_app()
        for _ in range(205):
            app._record_pattern_edit()
        self.assertEqual(len(app.undo_stack), 200)

    def test_undo_restores_the_pattern_that_was_edited(self):
        app = self.make_app()
        app._record_pattern_edit()
        app.project.set_event(1, 0, NoteEvent(note=64))
        app.project.add_pattern()
        app._record_pattern_edit()
        app.project.set_event(1, 1, NoteEvent(note=65))
        app.undo()
        self.assertEqual(app.project.current_pattern, 1)
        self.assertNotIn(1, app.project.channels[0].events)
        app.undo()
        self.assertEqual(app.project.current_pattern, 0)
        self.assertNotIn(0, app.project.channels[0].events)


if __name__ == "__main__":
    unittest.main()
