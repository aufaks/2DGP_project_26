import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import (SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN, SDLK_DOWN, SDLK_ESCAPE,
                    SDLK_RETURN, SDLK_RIGHT, SDLK_c)

import main
from stage_progress import StageProgress
from stage_select import StageSelect
from title_screen import TitleScreen


class ProgressTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'progress.json'
        self.progress = StageProgress.load(self.path)
        self.menu = StageSelect.__new__(StageSelect)
        self.menu.progress = self.progress
        self.menu.world = self.menu.stage = 1
        self.menu.show_worlds()

    def test_world_boundary_and_replay_keep_earned_unlocks(self):
        for stage in range(1, 10):
            self.assertTrue(self.progress.unlocked(1, stage))
            self.assertFalse(self.progress.unlocked(2, 1))
            self.progress.finish(1, stage)
        restored = StageProgress.load(self.path)
        self.assertEqual(restored.resume_stage, (2, 1))
        self.assertTrue(restored.unlocked(2, 1))
        self.assertFalse(restored.unlocked(2, 2))
        restored.enter(1, 3)
        self.assertEqual(StageProgress.load(self.path).resume_stage, (1, 3))
        self.assertEqual(len(StageProgress.load(self.path).cleared), 9)

    def test_title_cheat_resume_and_confirmed_reset(self):
        def send(key):
            event = SimpleNamespace(type=SDL_KEYDOWN, key=key)
            with patch.object(main, 'get_events', return_value=[event]):
                main.handle_events()

        title = TitleScreen.__new__(TitleScreen)
        title.progress = self.progress
        title.focus_default()
        with patch.multiple(main, screen='title', title_screen=title, stage_select=self.menu,
                            progress=self.progress, world_number=1, stage_number=1, game_complete=False), \
                patch.object(main, 'reset_world') as reset:
            self.assertFalse(self.menu.available(9))
            send(SDLK_c)
            self.assertTrue(StageProgress.load(self.path).all_open)
            self.assertEqual(self.progress.cleared, set())
            send(SDLK_RETURN)
            self.menu.show_stages(4)
            self.menu.stage = 9
            send(SDLK_RETURN)
            self.assertEqual(main.screen, 'stage_entry')
            self.assertEqual(StageProgress.load(self.path).resume_stage, (4, 9))
            main.screen = 'title'
            title.focus_default()
            send(SDLK_RETURN)
            self.assertEqual((main.world_number, main.stage_number), (4, 9))
            self.assertEqual(reset.call_count, 2)
            self.progress.finish(4, 9)
            main.screen = 'select'
            self.menu.show_worlds()
            click = SimpleNamespace(type=SDL_MOUSEBUTTONDOWN, x=1135, y=660, button=1)
            with patch.object(main, 'get_events', return_value=[click]):
                main.handle_events()
            send(SDLK_ESCAPE)
            self.assertTrue(self.progress.all_open)
            send(SDLK_DOWN)
            send(SDLK_RETURN)
            send(SDLK_RIGHT)
            send(SDLK_RETURN)
            restored = StageProgress.load(self.path)
            self.assertEqual((restored.all_open, restored.cleared, restored.resume_stage),
                             (False, set(), None))
            self.assertTrue(self.menu.available(1))
            self.assertFalse(self.menu.available(2))
            self.assertEqual((self.menu.mode, self.menu.world, self.menu.stage), ('world', 1, 1))
            send(SDLK_ESCAPE)
            self.assertEqual(title.ACTIONS[title.selected], 'start')

    def test_invalid_records_do_not_allow_skipping_stages(self):
        for data in ('{', '{"resume":[4,9],"cleared":[null,[true,1],[4,10]],"all_open":"yes"}'):
            self.path.write_text(data, encoding='utf-8')
            record = StageProgress.load(self.path)
            self.assertFalse(record.unlocked(4, 9))
            self.assertIsNone(record.resume_stage)
