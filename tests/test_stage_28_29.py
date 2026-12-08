import math
import unittest
from unittest.mock import Mock, patch

from action_recorder import ActionRecorder
from echo_character import EchoCharacter
from game_commands import PlayerCommand
from main_character import MainCharacter
from stage_map import StageMap
from stage_progress import stage_path


DT = 1 / 60
IDLE = PlayerCommand()
SPRITES = (None, None, None)


class PuzzleRun:
    def __init__(self, test, number):
        self.test = test
        self.stage = StageMap(stage_path(2, number))
        self.player = MainCharacter(*self.stage.player_spawn, collision_map=self.stage,
                                    sprite_images=SPRITES)
        self.echo = None
        self.recorder = ActionRecorder()
        self.recording = False

    @property
    def actor(self):
        return self.echo if self.recording else self.player

    def step(self, command=IDLE):
        if self.recording:
            self.recorder.record(command)
            MainCharacter.update(self.echo, DT, command)
        else:
            self.player.update(DT, command)
            if self.echo is not None:
                self.echo.update(DT)
        self.test.assertFalse(self.stage.touches_lethal_laser(self.player))
        actors = [self.player] if self.echo is None else [self.player, self.echo]
        self.stage.update_mechanisms(actors, DT)
        self.test.assertFalse(self.stage.touches_lethal_laser(self.player))
        if self.echo is not None and not self.recording and self.echo.finished:
            self.stage.item_system.drop(self.echo)
            self.stage.item_system.remove_echo_items(self.echo)
            self.echo = None

    def wait(self, ticks):
        for _ in range(ticks):
            self.step()

    def walk(self, target, *, footing=None, jump=False):
        for tick in range(180):
            actor = self.actor
            distance = target - actor.x
            if (not (jump and tick == 0) and abs(distance) < 4 and
                    (footing is None or actor.grounded and abs(actor.y - footing) < 2)):
                return
            move = (1 if distance >= 4 else -1 if distance <= -4 else 0)
            self.step(PlayerCommand(move_x=move, jump_pressed=jump and tick == 0))
        self.test.fail(f'Could not reach x={target}, y={footing}; actor at '
                       f'({actor.x:.1f}, {actor.y:.1f})')

    def record(self, commands):
        self.test.assertIsNone(self.echo)
        snapshot = self.stage.capture_state()
        self.recorder.start(self.player)
        self.recording = True
        self.player.frozen = True
        self.echo = EchoCharacter(self.recorder.start_pose, (), self.stage,
                                  SPRITES, recording=True)
        commands()
        self.test.assertLess(len(self.recorder.frames), 600)
        self.recorder.stop()
        self.stage.restore_state(snapshot)
        self.player.frozen = False
        self.recording = False
        self.echo = None

    def play(self):
        self.echo = EchoCharacter(self.recorder.start_pose, self.recorder.frames,
                                  self.stage, SPRITES)

    def assert_goal(self):
        left, bottom, right, top = self.player.get_collision_box()
        xl, yb, xr, yt = self.stage.stage_exits[0].rect
        self.test.assertTrue(self.player.grounded and right > xl and left < xr
                             and top > yb and bottom < yt)


@patch('stage_map.load_image', return_value=Mock(w=2048, h=2048))
class LateWorldTwoTests(unittest.TestCase):
    def test_28_water_can_relay_then_service_contact(self, _load_image):
        run = PuzzleRun(self, 8)
        can = run.stage.item_system.items[0]
        gate = run.stage.doors['gallery_gate']

        run.walk(281, footing=132, jump=True)
        run.step(PlayerCommand(interact_held=True))
        self.assertIsNone(run.stage.item_system.held_for(run.player))

        def fetch_can():
            run.walk(686, footing=132)
            run.step(PlayerCommand(interact_held=True))
            self.assertIs(run.stage.item_system.held_for(run.echo), can)
            run.walk(281, footing=132)
            run.step(PlayerCommand(item_drop_pressed=True))

        run.record(fetch_can)
        self.assertEqual(can.rect[0], 665)
        run.play()
        run.wait(len(run.recorder.frames) + 2)
        run.step(PlayerCommand(interact_held=True))
        self.assertIs(run.stage.item_system.held_for(run.player), can)
        run.walk(181, footing=156, jump=True)
        run.step(PlayerCommand(item_use_pressed=True))
        run.wait(124)
        run.walk(388, footing=550, jump=True)
        self.assertFalse(gate.is_open)

        def reach_lower_contact():
            run.walk(480, footing=132)
            run.walk(775, footing=132)
            self.assertTrue(gate.is_open)
            run.wait(175)

        run.record(reach_lower_contact)
        self.assertFalse(gate.is_open)
        run.play()
        run.walk(855, footing=414)
        run.wait(12)
        self.assertTrue(gate.is_open)
        run.walk(1250, footing=414)
        run.assert_goal()

    def test_29_spotlight_then_synchronized_contacts(self, _load_image):
        run = PuzzleRun(self, 9)
        light = run.stage.light_plant
        gate = run.stage.doors['seal_gate']
        run.walk(150, footing=320)
        run.step(PlayerCommand(interact_held=True))
        self.assertIs(light.controller, run.player)
        for _ in range(480):
            target = math.atan2(light.leaf_y - 8 - light.lamp_y,
                                light.plant_x - light.lamp_x)
            error = target - light.angle
            run.step(PlayerCommand(aim_y=1 if error > .012 else -1 if error < -.012 else 0))
            if light.leaf_y >= light.max_y:
                break
        self.assertEqual(light.leaf_y, light.max_y)
        run.step(PlayerCommand(interact_held=True))
        run.walk(234, footing=320)
        run.walk(420, footing=490, jump=True)
        run.walk(690, footing=610, jump=True)

        def reach_service_contact():
            run.walk(780, footing=132)
            run.walk(1067, footing=132)
            self.assertTrue(run.stage.pressure_plates[1].is_pressed)
            self.assertFalse(gate.is_open)
            run.wait(87)

        run.record(reach_service_contact)
        self.assertFalse(gate.is_open)
        run.play()
        run.walk(960, footing=452)
        run.wait(len(run.recorder.frames))
        self.assertIsNone(run.echo)
        self.assertTrue(gate.is_open)
        self.assertFalse(run.stage.pressure_plates[1].is_pressed)
        run.walk(1250, footing=452)
        run.assert_goal()
