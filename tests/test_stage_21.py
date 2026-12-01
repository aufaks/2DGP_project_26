import unittest
from unittest.mock import Mock, patch

from echo_character import EchoCharacter
from game_commands import PlayerCommand
from main_character import MainCharacter
from stage_map import StageMap
from stage_progress import stage_path


class Stage21Tests(unittest.TestCase):
    def setUp(self):
        with patch('stage_map.load_image', return_value=Mock(w=256, h=256)):
            self.stage = StageMap(stage_path(2, 1))
        self.player = MainCharacter(x=100, y=82, collision_map=self.stage,
                                    sprite_images=(None, None, None))
        self.echo = EchoCharacter(self.player.capture_pose(), (), self.stage,
                                  (None, None, None), recording=True)

    def tick(self, actor, command):
        MainCharacter.update(actor, 1 / 60, command)
        self.stage.update_mechanisms([actor], 1 / 60)

    def test_echo_can_reach_key_and_state_can_rewind(self):
        before = self.stage.capture_state()
        def jump_to(target):
            self.tick(self.echo, PlayerCommand(move_x=1, jump_pressed=True))
            for _ in range(160):
                self.tick(self.echo, PlayerCommand(move_x=int(self.echo.x < target)))
                if self.echo.grounded:
                    return
            self.fail('Echo failed to land')
        def walk_to(target):
            for _ in range(200):
                if self.echo.x >= target:
                    return
                self.tick(self.echo, PlayerCommand(move_x=1))
            self.fail('Echo failed to reach the edge')
        jump_to(115)
        walk_to(175)
        jump_to(320)
        self.assertEqual(self.echo.y, 375)
        walk_to(445)
        jump_to(590)
        self.assertEqual(self.echo.y, 470)
        walk_to(730)
        jump_to(900)
        self.assertEqual(self.echo.y, 560)
        walk_to(970)
        self.tick(self.echo, PlayerCommand(interact_held=True))
        self.assertIs(self.stage.item_system.owner, self.echo)
        self.stage.restore_state(before)
        self.assertIsNone(self.stage.item_system.held)
        self.assertEqual(self.stage.item_system.items[0].item_id, 'world02_key')

    def test_key_falls_to_ground_and_opens_door_only_for_holder(self):
        key = self.stage.item_system.items[0]
        key.rect = (780, 510, 824, 554)
        for _ in range(120):
            self.tick(self.player, PlayerCommand())
        self.assertEqual(key.rect[1], 82)
        self.player.x = 790
        self.tick(self.player, PlayerCommand(interact_held=True))
        self.assertIs(self.stage.item_system.held, key)
        self.player.x = 1063
        self.tick(self.player, PlayerCommand())
        door = self.stage.key_doors[0]
        self.assertTrue(door.opening)
        self.assertFalse(door.is_open)
        checkpoint = self.stage.capture_state()
        for _ in range(30):
            self.tick(self.player, PlayerCommand())
        self.assertTrue(self.stage.key_doors[0].is_open)
        self.stage.restore_state(checkpoint)
        self.assertFalse(door.is_open)
        self.assertTrue(door.opening)
        self.assertGreater(door.open_progress, 0)

    def test_cloud_is_solid_for_echo_only(self):
        stage = self.stage
        self.assertTrue(stage.is_supported(300, 375, 36, is_echo=True))
        self.assertFalse(stage.is_supported(300, 375, 36, is_echo=False))
