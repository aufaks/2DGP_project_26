import unittest
from types import SimpleNamespace
from unittest.mock import patch

from action_recorder import ActionRecorder
from echo_character import EchoCharacter
from game_commands import PlayerCommand
from main_character import MainCharacter
from stage_map import StageMap
from stage_progress import stage_path


class StageSixTests(unittest.TestCase):
    def setUp(self):
        with patch('stage_map.load_image'):
            self.stage = StageMap(stage_path(1, 6))
        image = SimpleNamespace()
        self.sprites = (image, image, image)

    def test_recorded_interaction_moves_platform_and_release_returns_it(self):
        actor = MainCharacter(x=170, y=100, collision_map=self.stage, sprite_images=self.sprites)
        recorder = ActionRecorder()
        recorder.start(actor)
        for _ in range(60):
            recorder.record(PlayerCommand(interact_held=True))
        recorder.stop()
        echo = EchoCharacter(recorder.start_pose, recorder.frames, self.stage, self.sprites)
        platform = self.stage.moving_platforms['crank_platform']
        start = platform.rect[0]
        for _ in range(60):
            echo.update(1 / 60)
            self.stage.update_mechanisms([echo], 1 / 60)
        self.assertAlmostEqual(platform.rect[0], start + 85)
        self.stage.update_mechanisms([], 1)
        self.assertAlmostEqual(platform.rect[0], start)
        self.stage.update_mechanisms([], 1)
        self.assertAlmostEqual(platform.rect[0], start)

    def test_platform_carries_actor_and_stops_at_right_endpoint(self):
        operator = MainCharacter(x=170, y=100, collision_map=self.stage, sprite_images=self.sprites)
        operator.last_command = PlayerCommand(interact_held=True)
        rider = MainCharacter(x=300, y=448, collision_map=self.stage, sprite_images=self.sprites)
        self.assertTrue(rider.grounded)
        for _ in range(60):
            self.stage.update_mechanisms([operator, rider], 1 / 60)
        self.assertAlmostEqual(rider.x, 385)
        self.assertTrue(rider.grounded)
        self.stage.update_mechanisms([operator], 20)
        self.assertEqual(self.stage.moving_platforms['crank_platform'].rect[0], 870)

    def test_crank_rotation_follows_platform_and_stops_at_ends(self):
        operator = MainCharacter(x=170, y=100, collision_map=self.stage, sprite_images=self.sprites)
        operator.last_command = PlayerCommand(interact_held=True)
        crank = self.stage.cranks[0]
        self.stage.update_mechanisms([operator], 1)
        clockwise_angle = crank.angle
        self.assertLess(clockwise_angle, 0)
        self.stage.update_mechanisms([], .5)
        self.assertGreater(crank.angle, clockwise_angle)
        self.stage.update_mechanisms([], 1)
        self.assertAlmostEqual(crank.angle, 0)
        self.stage.update_mechanisms([], 1)
        self.assertAlmostEqual(crank.angle, 0)
        self.stage.update_mechanisms([operator], 20)
        end_angle = crank.angle
        self.stage.update_mechanisms([operator], 1)
        self.assertEqual(crank.angle, end_angle)

    def test_interaction_requires_actor_in_range_and_grounded(self):
        actor = MainCharacter(x=400, y=100, collision_map=self.stage, sprite_images=self.sprites)
        actor.last_command = PlayerCommand(interact_held=True)
        self.stage.update_mechanisms([actor], 1)
        self.assertEqual(self.stage.moving_platforms['crank_platform'].rect[0], 260)
        actor.x = 170
        actor.grounded = False
        self.stage.update_mechanisms([actor], 1)
        self.assertEqual(self.stage.moving_platforms['crank_platform'].rect[0], 260)

    def test_lower_floor_jump_cannot_reach_elevated_platforms(self):
        actor = MainCharacter(x=180, y=100, collision_map=self.stage, sprite_images=self.sprites)
        highest = actor.y
        for frame in range(90):
            actor.update(1 / 60, PlayerCommand(jump_pressed=frame == 0))
            highest = max(highest, actor.y)
        self.assertLess(highest, self.stage.moving_platforms['crank_platform'].rect[3])
        self.assertEqual(self.stage.player_spawn[1], 448)
        self.assertEqual(self.stage.stage_exits[0].rect[1], 448)

    def test_player_can_jump_across_starting_gap(self):
        actor = MainCharacter(x=145, y=448, collision_map=self.stage, sprite_images=self.sprites)
        platform = self.stage.moving_platforms['crank_platform']
        self.assertGreater(platform.rect[0], self.stage.collision_rects[1][2])
        for frame in range(90):
            actor.update(1 / 60, PlayerCommand(move_x=1, jump_pressed=frame == 0))
            if actor.grounded and actor.x >= platform.rect[0] and actor.y == platform.rect[3]:
                break
        else:
            self.fail('Player could not jump onto the starting platform')


if __name__ == '__main__':
    unittest.main()
