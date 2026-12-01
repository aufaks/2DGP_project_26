import unittest
from unittest.mock import Mock, patch
from game_commands import PlayerCommand
from main_character import MainCharacter
from echo_character import EchoCharacter
from stage_map import StageMap
from stage_progress import stage_path
from echo_slot_ui import EchoSlotUI
import game_world
import main


class Stage23Tests(unittest.TestCase):
    def setUp(self):
        with patch('stage_map.load_image', return_value=Mock(w=1024, h=1024)):
            self.stage = StageMap(stage_path(2, 3))
        self.player = MainCharacter(258, 200, collision_map=self.stage, sprite_images=(None,) * 3)

    def test_glass_blocks_player_but_not_echo(self):
        body = self.stage.move_actor(268, 205, 36, 60, 60, 0, is_echo=False)
        echo = self.stage.move_actor(268, 205, 36, 60, 60, 0, is_echo=True)
        self.assertAlmostEqual(body[0], self.stage.glass_walls[0][0][0] - 18)
        self.assertEqual(echo[0], 328)

    def test_laser_kills_player_but_not_echo(self):
        (left, bottom, right, top), _, _, _ = self.stage.lasers[0]
        self.player.x, self.player.y = (left + right) / 2, bottom
        echo = EchoCharacter(self.player.capture_pose(), (), self.stage,
                             (None,) * 3, recording=True)
        self.assertTrue(self.stage.touches_lethal_laser(self.player))
        self.assertFalse(self.stage.touches_lethal_laser(echo))
        self.player.x = right + self.player.COLLIDER_WIDTH / 2 + 1
        self.assertFalse(self.stage.touches_lethal_laser(self.player))
        self.player.x = (left + right) / 2
        with patch.object(main, 'player', self.player), \
                patch.object(main, 'level_map', self.stage), \
                patch.object(main, 'active_echo', echo), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(game_world, 'update'):
            main.update_world(1 / 60)
            self.assertEqual(main.screen, 'game_over')

    def test_laser_detects_player_moved_by_mechanism(self):
        (left, bottom, right, _), _, _, _ = self.stage.lasers[0]
        self.player.x, self.player.y = right + 100, bottom
        def move_player(actors, dt):
            self.player.x = (left + right) / 2
        with patch.object(self.stage, 'update_mechanisms', side_effect=move_player), \
                patch.object(main, 'player', self.player), \
                patch.object(main, 'level_map', self.stage), \
                patch.object(main, 'active_echo', None), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(game_world, 'update'):
            main.update_world(1 / 60)
            self.assertEqual(main.screen, 'game_over')

    def test_floor_clears_ui_and_stone_matches_collision(self):
        floor = self.stage.collision_rects[0]
        self.assertGreater(floor[3] * self.stage.camera_zoom,
                           EchoSlotUI.CENTER_Y + EchoSlotUI.SIZE / 2)
        wall = self.stage.glass_walls[0][0]
        upper = self.stage.collision_rects[1]
        self.assertEqual((upper[0], upper[2]), (wall[0], wall[2]))
        self.assertEqual((floor[3], upper[1]), (wall[1], wall[3]))
        self.assertEqual(self.stage.stage_exits[0].rect[2], self.stage.pixel_width)
        self.assertEqual(self.stage.collision_rects[3][2], self.stage.pixel_width)
        spawn = MainCharacter(*self.stage.player_spawn, collision_map=self.stage,
                              sprite_images=(None,) * 3)
        self.assertTrue(spawn.grounded)
        self.assertLess(spawn.get_collision_box()[2], self.stage.water_plants.platforms[0][0])
        for _, (left, bottom, right, top), source in self.stage.images:
            self.assertAlmostEqual((source[2] / source[3]) /
                                   ((right - left) / (top - bottom)), 1, delta=0.005)

    def test_water_can_raises_waits_and_retracts_with_rider(self):
        plant = self.stage.water_plants
        actor = self.player
        actor.x, actor.y, actor.grounded = plant.positions[0], plant.initial, True
        can = self.stage.item_system.items[0]
        self.stage.item_system.held, self.stage.item_system.owner = can, actor
        self.stage.item_system.items.remove(can)
        before = self.stage.capture_state()
        actor.last_command = PlayerCommand(item_use_pressed=True)
        self.stage.update_mechanisms([actor])
        self.assertGreater(actor.y, plant.initial)
        actor.last_command = PlayerCommand()
        for _ in range(119): self.stage.update_mechanisms([actor])
        self.assertAlmostEqual(plant.tops[0], plant.maximum, delta=1)
        for _ in range(55): self.stage.update_mechanisms([actor])
        self.assertAlmostEqual(plant.tops[0], plant.maximum, delta=1)
        for _ in range(125): self.stage.update_mechanisms([actor])
        self.assertAlmostEqual(plant.tops[0], plant.initial, delta=1)
        self.assertAlmostEqual(actor.y, plant.initial, delta=1)
        self.stage.restore_state(before)
        self.assertEqual(plant.timers[0], -1)

    def test_can_only_activates_plant_under_owner(self):
        can = self.stage.item_system.items[0]
        self.stage.item_system.held, self.stage.item_system.owner = can, self.player
        self.stage.item_system.items.remove(can)
        self.player.x, self.player.y, self.player.grounded = 488, 175, True
        self.assertFalse(self.stage.item_system.use(self.player, self.stage))
        self.player.x = 580
        self.assertTrue(self.stage.item_system.use(self.player, self.stage))

    def test_can_activates_plant_at_platform_edge(self):
        plant = self.stage.water_plants
        self.player.x, self.player.y, self.player.grounded = plant.positions[0] + 80, plant.initial, True
        self.assertTrue(plant.activate_at(self.player))

    def test_crown_uses_visible_sprite_and_edge_rider_moves_with_platform(self):
        plant = self.stage.water_plants
        self.assertEqual(plant.crown_clip, (0, 174, 2160, 370))
        actor = self.player
        actor.x, actor.y, actor.grounded = plant.positions[0] + 80, plant.initial, True
        plant.timers[0] = 0
        plant.update([actor], 0.5)
        self.assertAlmostEqual(actor.y, plant.tops[0])

    def test_growing_plant_catches_falling_player_when_it_rises_into_them(self):
        plant = self.stage.water_plants
        plant.timers[0] = 0
        plant.update([], 1.5)
        old_top = plant.tops[0]
        actor = self.player
        actor.x = plant.positions[0]
        actor.y = old_top - 1
        actor.grounded = False
        actor.velocity_y = -100

        actor.update(1 / 60)
        self.assertLess(actor.y, old_top)
        self.stage.update_mechanisms([actor], 1 / 60)

        self.assertTrue(actor.grounded)
        self.assertAlmostEqual(actor.y, plant.tops[0])
        self.assertEqual(actor.velocity_y, 0)

    def test_old_route_is_blocked_by_horizontal_laser(self):
        actor = self.player
        actor.x, actor.y, actor.grounded = 208, 175, True
        self.stage.item_system.held = self.stage.item_system.items.pop()
        self.stage.item_system.owner = actor

        def step(command):
            actor.update(1 / 60, command)
            self.stage.update_mechanisms([actor])

        step(PlayerCommand(item_use_pressed=True))
        for _ in range(118):
            step(PlayerCommand())
        step(PlayerCommand(move_x=1, jump_pressed=True))
        for _ in range(290):
            step(PlayerCommand(move_x=1 if actor.x < 1054 else 0))
            if self.stage.touches_lethal_laser(actor):
                break
        else:
            self.fail('The former route should intersect the horizontal laser')

    def test_laser_spans_from_emitter_to_right_edge(self):
        (left, bottom, right, top), emitter, _, _ = self.stage.lasers[0]
        self.assertAlmostEqual(left, emitter[2])
        self.assertEqual(right, self.stage.pixel_width)
        self.assertLess(top - bottom, right - left)
        for x in (left + 40, (left + right) / 2, right - 20):
            self.player.x, self.player.y = x, (bottom + top) / 2
            self.assertTrue(self.stage.touches_lethal_laser(self.player))

    def test_echo_can_raise_route_over_laser(self):
        player = MainCharacter(445, 680, collision_map=self.stage, sprite_images=(None,) * 3)
        pose = player.capture_pose()
        can = self.stage.item_system.items[0]
        can.rect = (417.5, 680, 472.5, 730)
        initial = self.stage.capture_state()
        ghost = EchoCharacter(pose, (), self.stage, (None,) * 3, recording=True)
        frames = []
        index, phase = 1, 'pickup'
        for _ in range(600):
            if phase == 'pickup':
                command = PlayerCommand(interact_held=True)
                phase = 'use'
            elif index >= 5:
                command = PlayerCommand()
            elif phase == 'use':
                target = self.stage.water_plants.positions[index]
                if (ghost.grounded and abs(ghost.x - target) < 12 and
                        abs(ghost.y - self.stage.water_plants.tops[index]) < 3):
                    command = PlayerCommand(item_use_pressed=True)
                    phase = 'jump'
                else:
                    command = PlayerCommand(move_x=1 if ghost.x < target - 3 else
                                            -1 if ghost.x > target + 3 else 0)
            elif phase == 'jump':
                if index == 4:
                    index = 5
                    command = PlayerCommand()
                else:
                    index += 1
                    phase = 'travel'
                    command = PlayerCommand(move_x=1, jump_pressed=True)
            else:
                target = self.stage.water_plants.positions[index]
                command = PlayerCommand(move_x=1 if ghost.x < target - 3 else
                                        -1 if ghost.x > target + 3 else 0)
                if ghost.grounded and abs(ghost.x - target) < 8:
                    phase = 'use'
            frames.append(command)
            MainCharacter.update(ghost, 1 / 60, command)
            self.stage.update_mechanisms([ghost])
        self.assertEqual(index, 5, 'Recording must activate all four plants')
        self.stage.restore_state(initial)
        echo = EchoCharacter(pose, frames, self.stage, (None,) * 3)
        target_index, started = 1, False
        for _ in frames:
            echo.update(1 / 60)
            plant = self.stage.water_plants
            if not started and plant.timers[1] >= .75:
                command = PlayerCommand(move_x=1, jump_pressed=True)
                started = True
            elif not started:
                command = PlayerCommand()
            elif target_index == 5:
                command = PlayerCommand(move_x=1, jump_pressed=player.grounded)
            else:
                target = plant.positions[target_index]
                move = 1 if player.x < target - 3 else -1 if player.x > target + 3 else 0
                if (player.grounded and abs(player.x - target) < 10 and
                        abs(player.y - plant.tops[target_index]) < 3):
                    target_index += 1
                    command = PlayerCommand(move_x=1, jump_pressed=True)
                else:
                    command = PlayerCommand(move_x=move)
            player.update(1 / 60, command)
            self.stage.update_mechanisms([player, echo])
            self.assertFalse(self.stage.touches_lethal_laser(player))
            left, bottom, right, top = player.get_collision_box()
            el, eb, er, et = self.stage.stage_exits[0].rect
            if player.grounded and right > el and left < er and top > eb and bottom < et:
                break
        else:
            self.fail('Player did not reach the exit above the laser')

    def test_recorded_echo_fetches_can_through_glass(self):
        start = MainCharacter(290, 175, collision_map=self.stage, sprite_images=(None,) * 3)
        pose = start.capture_pose()
        initial = self.stage.capture_state()
        ghost = EchoCharacter(pose, (), self.stage, (None,) * 3, recording=True)
        frames = []
        for _ in range(600):
            has_can = self.stage.item_system.owner is ghost
            if has_can:
                command = PlayerCommand(move_x=-1, item_drop_pressed=ghost.x < 300)
            else:
                jump = ghost.grounded and ((480 < ghost.x < 510 and ghost.y < 160)
                                           or (1130 < ghost.x < 1170 and ghost.y < 200))
                command = PlayerCommand(move_x=int(ghost.x < 1273), jump_pressed=jump,
                                        interact_held=ghost.x >= 1223 and ghost.grounded)
            frames.append(command)
            MainCharacter.update(ghost, 1 / 60, command)
            self.stage.update_mechanisms([ghost])
            if command.item_drop_pressed:
                break
        else:
            self.fail('Recording could not bring the can back within ten seconds')
        self.stage.restore_state(initial)
        echo = EchoCharacter(pose, frames, self.stage, (None,) * 3)
        for _ in frames:
            echo.update(1 / 60)
            self.stage.update_mechanisms([echo])
        self.assertIsNone(self.stage.item_system.held)
        can = self.stage.item_system.items[0]
        self.assertLess(can.rect[0], self.stage.glass_walls[0][0][0])


if __name__ == '__main__':
    unittest.main()
