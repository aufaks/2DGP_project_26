import unittest
from types import SimpleNamespace
from unittest.mock import patch

import game_world
import main
from action_recorder import ActionRecorder
from echo_character import EchoCharacter
from game_commands import PlayerCommand
from main_character import MainCharacter
from stage_map import StageMap
from stage_progress import stage_path


class StageSevenTests(unittest.TestCase):
    def setUp(self):
        self.images = (SimpleNamespace(),) * 3
        with patch('stage_map.load_image'):
            self.seven = StageMap(stage_path(1, 7))

    def actor(self, stage, x, y=149):
        return MainCharacter(x=x, y=y, collision_map=stage, sprite_images=self.images)

    def test_crank_changes_wind_while_held(self):
        stage = self.seven
        operator = self.actor(stage, 215)
        wind = stage.wind_zones['sky_wind']
        operator.last_command = PlayerCommand(interact_held=True)
        stage.update_mechanisms([operator], 1 / 60)
        self.assertTrue(wind.active)
        self.assertGreater(stage.wind_acceleration_at(500, 250), 0)
        operator.last_command = PlayerCommand()
        stage.update_mechanisms([operator], 1 / 60)
        self.assertFalse(wind.active)
        self.assertLess(stage.wind_acceleration_at(500, 250), 0)

    def test_replayed_interaction_changes_wind(self):
        stage = self.seven
        actor = self.actor(stage, 200)
        recorder = ActionRecorder()
        recorder.start(actor)
        recorder.record(PlayerCommand(interact_held=True))
        recorder.stop()
        echo = EchoCharacter(recorder.start_pose, recorder.frames, stage, self.images)
        echo.update(1 / 60)
        stage.update_mechanisms([echo], 1 / 60)
        self.assertTrue(stage.wind_zones['sky_wind'].active)

    def test_recording_rewinds_stage_seven_wind(self):
        stage = self.seven
        actor = self.actor(stage, 110)
        recorder = ActionRecorder()
        layers = [[] for _ in range(6)]
        layers[3].append(actor)
        with patch.object(main, 'player', actor), patch.object(main, 'level_map', stage), \
             patch.object(main, 'action_recorder', recorder), \
             patch.object(main, 'recording_echo', None), \
             patch.object(main, 'recording_stage_state', None), \
             patch.object(main, 'echo_start_preview', None), \
             patch.object(main, 'saved_echo_position', None), \
             patch.object(game_world, 'world', layers):
            main.start_recording()
            recorder.record(PlayerCommand())
            stage.wind_zones['sky_wind'].active = True
            main.stop_recording()
            self.assertFalse(stage.wind_zones['sky_wind'].active)

    def test_tailwind_allows_gap_jump_and_headwind_does_not(self):
        stage = self.seven
        wind = stage.wind_zones['sky_wind']
        reached = []
        for active in (False, True):
            wind.active = active
            actor = self.actor(stage, 340)
            landed = False
            for tick in range(120):
                actor.update(1 / 60, PlayerCommand(move_x=1, jump_pressed=tick == 0))
                if actor.grounded and actor.x >= 830:
                    landed = True
                    break
                if actor.y < -100:
                    break
            reached.append(landed)
        self.assertEqual(reached, [False, True])


if __name__ == '__main__':
    unittest.main()
