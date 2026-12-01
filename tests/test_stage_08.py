import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import game_world
import main
from game_commands import PlayerCommand
from main_character import MainCharacter
from echo_character import EchoCharacter
from action_recorder import ActionRecorder
from stage_map import StageMap
from stage_progress import stage_path


class StageEightTests(unittest.TestCase):
    def setUp(self):
        with patch('stage_map.load_image'):
            self.stage = StageMap(stage_path(1, 8))
        self.images = (SimpleNamespace(),) * 3

    def character(self, x, y):
        return MainCharacter(x=x, y=y, collision_map=self.stage, sprite_images=self.images)

    def echo(self, x, y):
        character = self.character(x, y)
        recorder = ActionRecorder()
        recorder.start(character)
        recorder.record(PlayerCommand())
        recorder.stop()
        return EchoCharacter(recorder.start_pose, recorder.frames, self.stage, self.images)

    def test_clouds_only_support_echoes(self):
        body = self.character(200, 500)
        clone = self.echo(200, 500)
        for _ in range(70):
            body.update(1 / 60, PlayerCommand())
            MainCharacter.update(clone, 1 / 60, PlayerCommand())
        self.assertEqual(body.y, 82)
        self.assertEqual(clone.y, 415)

    def test_cloud_blocks_echo_from_below_and_from_side_but_not_body(self):
        # At y=300 the middle cloud is overhead, and the right column is alongside.
        x, y, grounded, hit = self.stage.move_actor(400, 305, 36, 60, 0, 30, is_echo=True)
        self.assertTrue(hit)
        self.assertEqual(y, 325)
        x, _, _, _ = self.stage.move_actor(740, 260, 36, 60, 50, 0, is_echo=True)
        self.assertEqual(x, 759)
        x, y, _, hit = self.stage.move_actor(740, 260, 36, 60, 50, 30, is_echo=False)
        self.assertEqual((x, y, hit), (790, 290, False))
        # The column joins the lowest cloud, leaving no space for a clone underneath.
        x, _, _, _ = self.stage.move_actor(900, 82, 36, 60, -200, 0, is_echo=True)
        self.assertEqual(x, 867)

    def test_both_levers_create_steps_and_restore_with_stage_state(self):
        actor = self.character(200, 415)
        actor.last_command = PlayerCommand(interact_held=True)
        self.stage.update_mechanisms([actor])
        self.assertFalse(self.stage.levers[0].active)
        for y in (415, 210):
            clone = self.echo(200, y)
            clone.grounded = True
            clone.last_command = PlayerCommand(interact_held=True)
            self.stage.update_mechanisms([clone])
            if y == 415:
                checkpoint = self.stage.capture_state()
                self.assertFalse(self.stage.platform_rects)
        self.assertEqual(len(self.stage.platform_rects), 1)
        self.stage.restore_state(checkpoint)
        self.assertEqual([lever.active for lever in self.stage.levers], [True, False])
        self.assertFalse(self.stage.platform_rects)

    def test_lever_draws_up_and_down_frames_at_same_position(self):
        lever = self.stage.levers[0]
        lever.image = Mock()
        lever.draw()
        up = lever.image.clip_draw.call_args.args
        lever.active = True
        lever.draw()
        down = lever.image.clip_draw.call_args.args
        self.assertEqual((up[0], down[0]), (175, 1062))
        self.assertEqual(up[1:], down[1:])

    def test_updraft_reaches_one_way_platform(self):
        actor = self.character(60, 82)
        highest = actor.y
        for _ in range(300):
            actor.update(1 / 60, PlayerCommand())
            highest = max(highest, actor.y)
        self.assertGreater(highest, 631)
        self.assertAlmostEqual(actor.y, 631, delta=1.0)
        self.assertTrue(actor.grounded)

    def test_recording_cannot_start_inside_cloud(self):
        self.assertFalse(self.stage.can_record_echo(self.character(200, 400)))
        self.assertFalse(self.stage.can_record_echo(self.character(800, 300)))
        self.assertTrue(self.stage.can_record_echo(self.character(200, 470)))

    def test_single_step_can_reach_goal(self):
        for lever in self.stage.levers:
            lever.active = True
        self.stage.update_mechanisms([])
        actor = self.character(950, 82)
        for target in (1040, 1190):
            for tick in range(180):
                actor.update(1 / 60, PlayerCommand(
                    move_x=int(actor.x < target), jump_pressed=tick == 0))
                if tick > 2 and actor.grounded:
                    break
            self.assertTrue(actor.grounded)
        self.assertEqual(actor.y, 365)

    def test_record_then_replay_activates_a_lever(self):
        actor = self.character(200, 470)
        recorder = ActionRecorder()
        layers = [[] for _ in range(6)]
        layers[3].append(actor)
        with patch.object(main, 'player', actor), patch.object(main, 'level_map', self.stage), \
             patch.object(main, 'action_recorder', recorder), \
             patch.object(main, 'recording_echo', None), \
             patch.object(main, 'recording_stage_state', None), \
             patch.object(main, 'echo_start_preview', None), \
             patch.object(main, 'saved_echo_position', None), \
             patch.object(game_world, 'world', layers):
            main.start_recording()
            clone = main.recording_echo
            for tick in range(45):
                command = PlayerCommand(interact_held=tick >= 25)
                recorder.record(command)
                MainCharacter.update(clone, 1 / 60, command)
                self.stage.update_mechanisms([clone])
            self.assertTrue(self.stage.levers[0].active)
            main.stop_recording()
            self.assertFalse(self.stage.levers[0].active)
            replay = EchoCharacter(recorder.start_pose, recorder.frames, self.stage, self.images)
            for _ in recorder.frames:
                replay.update(1 / 60)
                self.stage.update_mechanisms([replay])
            self.assertTrue(self.stage.levers[0].active)


if __name__ == '__main__':
    unittest.main()
