import math
import unittest
from unittest.mock import Mock, patch

from action_recorder import ActionRecorder
from echo_character import EchoCharacter
from game_commands import PlayerCommand
from main_character import MainCharacter
from stage_map import StageMap
from stage_progress import stage_path


class World2RelayTests(unittest.TestCase):
    DT = 1 / 60
    SPRITES = (None,) * 3

    def load_stage(self, number):
        with patch('stage_map.load_image', return_value=Mock(w=1024, h=1024)):
            self.stage = StageMap(stage_path(2, number))
        self.player = MainCharacter(*self.stage.player_spawn,
                                    collision_map=self.stage, sprite_images=self.SPRITES)
        self.echo = None

    def start_recording(self):
        self.checkpoint = self.stage.capture_state()
        self.recorder = ActionRecorder()
        self.recorder.start(self.player)
        self.ghost = EchoCharacter(self.recorder.start_pose, (), self.stage,
                                   self.SPRITES, recording=True)

    def record(self, command=PlayerCommand()):
        self.assertTrue(self.recorder.is_recording, 'Route exceeded the 10-second recording')
        self.recorder.record(command)
        MainCharacter.update(self.ghost, self.DT, command)
        self.stage.update_mechanisms([self.ghost], self.DT)

    def prepare_replay(self):
        self.recorder.stop()
        self.stage.restore_state(self.checkpoint)

    def replay(self):
        self.echo = EchoCharacter(self.recorder.start_pose, self.recorder.frames,
                                  self.stage, self.SPRITES)

    def tick(self, command=PlayerCommand()):
        self.player.update(self.DT, command)
        actors = [self.player]
        if self.echo is not None and not self.echo.finished:
            self.echo.update(self.DT)
            actors.append(self.echo)
        self.stage.update_mechanisms(actors, self.DT)
        self.assertFalse(self.stage.touches_lethal_laser(self.player))

    def walk_until(self, actor, target, step, limit=250):
        for _ in range(limit):
            if abs(actor.x - target) <= 4:
                return
            step(PlayerCommand(move_x=1 if actor.x < target else -1))
        self.fail(f'Actor could not walk to x={target}, stopped at {(actor.x, actor.y)}')

    def jump_to(self, x, y, pause=0):
        if pause:
            self.tick(PlayerCommand(jump_pressed=True))
            for _ in range(pause - 1):
                self.tick()
        for tick in range(95):
            move = 0 if abs(self.player.x - x) <= 3 else 1 if self.player.x < x else -1
            self.tick(PlayerCommand(move_x=move, jump_pressed=tick == 0 and not pause))
            if self.player.grounded and abs(self.player.y - y) <= 1:
                return
        self.fail(f'Failed to land at elevation {y}, ended at {(self.player.x, self.player.y)}')

    def assert_at_exit(self):
        left, bottom, right, top = self.player.get_collision_box()
        el, eb, er, et = self.stage.stage_exits[0].rect
        self.assertTrue(self.player.grounded and right > el and left < er
                        and top > eb and bottom < et)

    def test_26_record_light_then_unlock_terrace(self):
        self.load_stage(6)
        lamp = self.stage.light_plant
        gate, = self.stage.doors.values()
        self.tick()
        self.assertFalse(gate.is_open)

        self.start_recording()
        self.walk_until(self.ghost, lamp.lamp_x, self.record)
        self.record(PlayerCommand(interact_held=True))
        for _ in range(330):
            if lamp.leaf_y >= lamp.max_y:
                break
            desired = math.atan2(lamp.leaf_y - 8 - lamp.lamp_y, lamp.plant_x - lamp.lamp_x)
            direction = 1 if desired - lamp.angle > .015 else -1 if desired - lamp.angle < -.015 else 0
            self.record(PlayerCommand(aim_y=direction))
        else:
            self.fail('Recorded spotlight should raise the plant before the echo leaves')
        self.assertFalse(gate.is_open)
        self.record(PlayerCommand(interact_held=True))
        self.record(PlayerCommand(jump_pressed=True))
        for _ in range(16):
            self.record()
        self.walk_until(self.ghost, 110, self.record)
        for _ in range(75):
            if self.ghost.grounded:
                break
            self.record()
        self.assertEqual(self.ghost.y, 323)
        self.assertTrue(gate.is_open)

        self.prepare_replay()
        self.assertFalse(gate.is_open)
        self.assertLess(lamp.leaf_y, lamp.max_y)
        self.replay()
        self.walk_until(self.player, 472, self.tick)
        self.assertFalse(gate.is_open, 'The gate should wait until the echo reaches its switch')
        for _ in range(95):
            move = int(self.player.x < lamp.plant_x - 3)
            self.tick(PlayerCommand(move_x=move, jump_pressed=self.player.grounded and self.player.y < 145))
            if self.player.grounded and abs(self.player.y - lamp.leaf_y) <= 1:
                break
        else:
            self.fail('The player should board the rising leaf during replay')
        while not self.echo.finished:
            self.tick()
        self.tick()
        self.assertTrue(gate.is_open, 'The gate must stay latched after the echo disappears')
        self.assertEqual(self.player.y, lamp.max_y)
        self.walk_until(self.player, 640, self.tick)
        self.jump_to(825, 510)
        self.walk_until(self.player, 1254, self.tick)
        self.assert_at_exit()

    def test_27_player_boards_before_echo_activates_the_ferry(self):
        self.load_stage(7)
        ferry, = self.stage.moving_platforms.values()
        switch, = self.stage.pressure_plates

        self.start_recording()
        self.walk_until(self.ghost, 635, self.record)
        self.assertTrue(switch.is_pressed, 'The echo should take the glass shortcut to the switch')
        for _ in range(250):
            self.record()
        self.prepare_replay()
        self.assertFalse(switch.is_pressed)
        self.assertEqual(ferry.rect[0], ferry.start_x)

        self.walk_until(self.player, 192, self.tick)
        self.jump_to(118, 328, pause=17)
        self.walk_until(self.player, 136, self.tick)
        self.jump_to(270, 496)
        self.walk_until(self.player, 577, self.tick)
        self.assertEqual(self.player.y, ferry.rect[3])
        self.assertEqual(ferry.rect[0], ferry.start_x)

        self.replay()
        for _ in self.recorder.frames:
            self.tick()
            if ferry.rect[0] == ferry.end_x:
                break
        else:
            self.fail('Replay should hold the switch until the ferry reaches the far dock')
        self.assertGreater(self.player.x, 960)
        self.walk_until(self.player, 1254, self.tick)
        self.assert_at_exit()
