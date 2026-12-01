import math
import unittest
from unittest.mock import Mock, patch

from game_commands import PlayerCommand
from main_character import MainCharacter
from echo_character import EchoCharacter
from stage_map import StageMap
from stage_progress import stage_path


class Stage22Tests(unittest.TestCase):
    def setUp(self):
        with patch('stage_map.load_image', return_value=Mock(w=1024, h=1024)):
            self.stage = StageMap(stage_path(2, 2))
        self.actor = MainCharacter(260, 316, collision_map=self.stage,
                                   sprite_images=(None, None, None))
        self.system = self.stage.light_plant

    def tick(self, command):
        self.actor.last_command = command
        self.stage.update_mechanisms([self.actor])

    def test_only_light_on_leaf_grows_plant_and_rewind_restores(self):
        initial = self.stage.capture_state()
        self.tick(PlayerCommand(interact_held=True))
        self.assertIs(self.system.controller, self.actor)
        self.system.angle = math.atan2(self.system.base_y - self.system.lamp_y,
                                       self.system.plant_x - self.system.lamp_x)
        before = self.system.leaf_y
        self.tick(PlayerCommand())
        self.assertFalse(self.system.illuminated)
        self.assertEqual(self.system.leaf_y, before)
        self.system.angle = math.atan2(self.system.leaf_y - 8 - self.system.lamp_y,
                                       self.system.plant_x - self.system.lamp_x)
        self.tick(PlayerCommand())
        self.assertTrue(self.system.illuminated)
        self.assertGreater(self.system.leaf_y, before)
        self.stage.restore_state(initial)
        self.assertEqual(self.system.leaf_y, before)
        self.assertIsNone(self.system.controller)

    def test_controls_adjust_and_release(self):
        self.tick(PlayerCommand(interact_held=True))
        start = self.system.angle
        self.tick(PlayerCommand(aim_y=1))
        self.assertGreater(self.system.angle, start)
        self.tick(PlayerCommand(interact_held=True))
        self.assertIsNone(self.system.controller)

    def test_rider_rises_with_leaf(self):
        self.tick(PlayerCommand(interact_held=True))
        rider = MainCharacter(760, self.system.leaf_y, collision_map=self.stage,
                              sprite_images=(None, None, None))
        rider.grounded = True
        self.system.angle = math.atan2(self.system.leaf_y - 8 - self.system.lamp_y,
                                       self.system.plant_x - self.system.lamp_x)
        self.actor.last_command = PlayerCommand()
        self.stage.update_mechanisms([self.actor, rider])
        self.assertEqual(rider.y, self.system.leaf_y)
        self.assertTrue(self.stage.is_supported(rider.x, rider.y, rider.COLLIDER_WIDTH))

    def test_recorded_light_can_raise_rider_over_wall(self):
        player = MainCharacter(230, 316, collision_map=self.stage, sprite_images=(None,) * 3)
        pose = player.capture_pose()
        ghost = EchoCharacter(pose, (), self.stage, (None,) * 3, recording=True)
        checkpoint = self.stage.capture_state()
        frames = []
        for tick in range(480):
            desired = math.atan2(self.system.leaf_y - 8 - self.system.lamp_y,
                                 self.system.plant_x - self.system.lamp_x)
            error = desired - self.system.angle
            aim = 1 if error > .01 else -1 if error < -.01 else 0
            command = PlayerCommand(interact_held=tick == 0, aim_y=aim)
            frames.append(command)
            MainCharacter.update(ghost, 1 / 60, command)
            self.stage.update_mechanisms([ghost])
        self.stage.restore_state(checkpoint)
        echo = EchoCharacter(pose, frames, self.stage, (None,) * 3)
        reached = False
        for _ in frames:
            echo.update(1 / 60)
            jump = player.grounded and ((270 < player.x < 310 and player.y > 300)
                    or (player.y == 41 and 590 < player.x < 700)
                    or (player.y > 330 and 720 <= player.x < 870))
            move = int((player.x < 750 or player.y > 330) and player.x < 920)
            player.update(1 / 60, PlayerCommand(move_x=move, jump_pressed=jump))
            self.stage.update_mechanisms([player, echo])
            if player.x > 870 and player.y >= 570:
                reached = True
                break
        self.assertTrue(reached, 'Recorded spotlight should let the player reach the wall top')
        for _ in range(300):
            player.update(1 / 60, PlayerCommand(move_x=1))
            self.stage.update_mechanisms([player])
            if player.grounded and player.y == 41 and player.x >= 1250:
                break
        self.assertTrue(player.grounded and player.y == 41 and player.x >= 1250,
                        'The player should be able to reach the exit after the wall')
