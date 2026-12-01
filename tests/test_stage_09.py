import unittest
from types import SimpleNamespace
from unittest.mock import patch

from action_recorder import ActionRecorder
from echo_character import EchoCharacter
from game_commands import PlayerCommand
from main_character import MainCharacter
from stage_map import StageMap
from stage_progress import stage_path


class StageNineTests(unittest.TestCase):
    def setUp(self):
        with patch('stage_map.load_image'):
            self.stage = StageMap(stage_path(1, 9))
        self.images = (SimpleNamespace(),) * 3

    def actor(self, x=110, y=81):
        return MainCharacter(x=x, y=y, collision_map=self.stage, sprite_images=self.images)

    def test_character_is_smaller_for_large_stage(self):
        actor = self.actor()
        self.assertLess(actor.DRAW_SIZE, MainCharacter.DRAW_SIZE)
        self.assertEqual(actor.COLLIDER_HEIGHT, MainCharacter.COLLIDER_HEIGHT)

    def board(self, actor):
        actor.x = 275
        MainCharacter.update(actor, 1 / 60, PlayerCommand(interact_held=True))
        self.assertIs(self.stage.cannon.occupant, actor)

    def test_board_adjust_and_jump_out(self):
        actor = self.actor()
        self.board(actor)
        self.assertEqual(self.stage.cannon.angle, 0)
        initial = self.stage.cannon.angle
        actor.update(1 / 60, PlayerCommand(move_x=-1))
        self.assertLess(self.stage.cannon.angle, initial)
        actor.update(1 / 60, PlayerCommand(move_x=1))
        actor.update(1 / 60, PlayerCommand(move_x=1))
        self.assertGreater(self.stage.cannon.angle, initial)
        for _ in range(200):
            actor.update(1 / 60, PlayerCommand(move_x=1))
        self.assertEqual(self.stage.cannon.angle, 90)
        for _ in range(300):
            actor.update(1 / 60, PlayerCommand(move_x=-1))
        self.assertEqual(self.stage.cannon.angle, -90)
        actor.update(1 / 60, PlayerCommand(jump_pressed=True))
        self.assertIsNone(self.stage.cannon.occupant)
        self.assertGreater(actor.velocity_y, 0)

    def test_recorded_echo_launches_body_breaks_wall_and_reaches_goal(self):
        stage = self.stage
        actor = self.actor()
        recorder = ActionRecorder()
        recorder.start(actor)
        echo = EchoCharacter(recorder.start_pose, (), stage, self.images, recording=True)
        saved = stage.capture_state()
        for tick in range(320):
            cmd = (PlayerCommand(jump_pressed=True) if tick in (0, 112, 240) else
                   PlayerCommand(move_x=1) if 80 <= tick < 111 or 130 <= tick < 160 else
                   PlayerCommand(move_x=-1) if 220 <= tick < 235 else PlayerCommand())
            recorder.record(cmd)
            MainCharacter.update(echo, 1 / 60, cmd)
            stage.update_mechanisms([actor, echo])
        self.assertGreater(stage.cannon.button_time, 0)
        recorder.stop()
        stage.restore_state(saved)
        for _ in range(48):
            actor.update(1 / 60, PlayerCommand(move_x=1))
        actor.update(1 / 60, PlayerCommand(interact_held=True))
        self.assertIs(stage.cannon.occupant, actor)
        echo = EchoCharacter(recorder.start_pose, recorder.frames, stage, self.images)
        for _ in range(400):
            actor.update(1 / 60, PlayerCommand(move_x=int(stage.cannon.angle < 58)))
            echo.update(1 / 60)
            if stage.cannon.broken:
                break
        self.assertTrue(stage.cannon.broken)
        self.assertGreater(actor.y, 572)
        for _ in range(150):
            actor.update(1 / 60, PlayerCommand(move_x=1))
            if actor.grounded and actor.x >= 1237:
                break
        self.assertTrue(actor.grounded)
        self.assertGreaterEqual(actor.x + actor.COLLIDER_WIDTH / 2, 1255)

    def test_start_platform_jump_cannot_reach_button(self):
        actor = self.actor(x=225, y=296)
        self.assertTrue(actor.grounded)
        for tick in range(100):
            actor.update(1 / 60, PlayerCommand(jump_pressed=tick == 0))
        self.assertEqual(self.stage.cannon.button_time, 0)

    def test_button_triggers_fire_effect_even_when_cannon_is_empty(self):
        cannon = self.stage.cannon
        button_actor = self.actor(x=245, y=cannon.button[1] - 60)
        cannon.angle = 35
        saved = self.stage.capture_state()
        cannon.hit_button(button_actor, button_actor.y - 5, True)
        self.assertGreater(cannon.fire_time, 0)
        self.assertEqual(cannon.fire_angle, 35)
        self.assertIsNone(cannon.occupant)
        self.assertFalse(cannon.flying)
        firing_state = self.stage.capture_state()
        cannon.angle = -30
        self.assertEqual(cannon.fire_angle, 35)
        self.stage.restore_state(saved)
        self.assertEqual(cannon.fire_time, 0)
        self.stage.restore_state(firing_state)
        self.assertGreater(cannon.fire_time, 0)
        self.assertEqual(cannon.fire_angle, 35)
        cannon.hit_button(button_actor, button_actor.y - 5, True)
        cannon.update(cannon.FIRE_EFFECT_DURATION + 0.1)
        self.assertEqual(cannon.fire_time, 0)

    def test_button_starts_effect_and_launch_for_occupied_cannon(self):
        cannon = self.stage.cannon
        actor = self.actor()
        self.board(actor)
        button_actor = self.actor(x=245, y=cannon.button[1] - 60)
        cannon.hit_button(button_actor, button_actor.y - 5, True)
        self.assertTrue(cannon.flying)
        self.assertGreater(cannon.fire_time, 0)

    def test_firing_squashes_and_rebounds_before_returning_to_idle(self):
        cannon = self.stage.cannon
        actor = self.actor(x=245, y=cannon.button[1] - 60)
        self.assertEqual(cannon.barrel_motion(), (1.0, 1.0, 0.0))
        cannon.hit_button(actor, actor.y - 5, True)
        width, height, recoil = cannon.barrel_motion()
        self.assertGreater(width, 1)
        self.assertLess(height, 1)
        self.assertGreater(recoil, 0)
        cannon.update(.14)
        width, height, recoil = cannon.barrel_motion()
        self.assertLess(width, 1)
        self.assertGreater(height, 1)
        cannon.update(cannon.FIRE_EFFECT_DURATION)
        self.assertEqual(cannon.barrel_motion(), (1.0, 1.0, 0.0))

    def test_cloud_stops_echo_but_not_body_during_flight(self):
        stage = self.stage
        stage.cannon.angle = 40
        body = self.actor()
        self.board(body)
        stage.cannon.flying = True
        for _ in range(45):
            body.update(1 / 60, PlayerCommand())
        self.assertGreater(body.x, 372)
        stage.cannon.occupant = None
        stage.cannon.flying = False
        recorder = ActionRecorder()
        seed = self.actor()
        recorder.start(seed)
        echo = EchoCharacter(recorder.start_pose, (), stage, self.images, recording=True)
        self.board(echo)
        stage.cannon.flying = True
        for _ in range(70):
            MainCharacter.update(echo, 1 / 60, PlayerCommand())
            if stage.cannon.occupant is None:
                break
        self.assertFalse(stage.cannon.flying)
        self.assertLess(echo.y + echo.COLLIDER_HEIGHT, 465)

    def test_cannon_and_broken_wall_restore(self):
        actor = self.actor()
        self.board(actor)
        saved = self.stage.capture_state()
        self.stage.cannon.angle = 60
        self.stage.cannon.broken = True
        self.stage.cannon.occupant = None
        self.stage.restore_state(saved)
        self.assertEqual(self.stage.cannon.angle, 0)
        self.assertFalse(self.stage.cannon.broken)
        self.assertIs(self.stage.cannon.occupant, actor)

    def test_angle_changes_flight_direction_and_vertical_cloud_blocks_echo(self):
        for angle, direction in ((-90, -1), (0, 0), (90, 1)):
            actor = self.actor()
            self.stage.cannon.occupant = None
            self.board(actor)
            self.stage.cannon.angle = angle
            self.stage.cannon.flying = True
            start_x, start_y = actor.x, actor.y
            actor.update(1 / 60, PlayerCommand())
            if direction:
                self.assertGreater((actor.x - start_x) * direction, 0)
                self.assertAlmostEqual(actor.y, start_y)
            else:
                self.assertAlmostEqual(actor.x, start_x)
                self.assertGreater(actor.y, start_y)
        x, _, _, _ = self.stage.move_actor(660, 120, 36, 60, 70, 0, is_echo=True)
        self.assertEqual(x, 687)
        x, _, _, _ = self.stage.move_actor(660, 120, 36, 60, 70, 0, is_echo=False)
        self.assertEqual(x, 730)


if __name__ == '__main__':
    unittest.main()
