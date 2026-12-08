import unittest
from unittest.mock import Mock, patch

from echo_character import EchoCharacter
from game_commands import PlayerCommand
from main_character import MainCharacter
from stage_map import StageMap
from stage_progress import stage_path


DT = 1 / 60
IDLE = PlayerCommand()
SPRITES = (None,) * 3


class PuzzleRun:
    def __init__(self, number):
        with patch('stage_map.load_image', return_value=Mock(w=1024, h=1024)):
            self.stage = StageMap(stage_path(2, number))
        self.player = MainCharacter(*self.stage.player_spawn, collision_map=self.stage,
                                    sprite_images=SPRITES)
        self.echo = None
        self.frames = None

    def begin_recording(self):
        self.snapshot = self.stage.capture_state()
        self.pose = self.player.capture_pose()
        self.frames = []
        self.echo = EchoCharacter(self.pose, (), self.stage, SPRITES, recording=True)
        self.player.frozen = True
        return self.echo

    def end_recording(self):
        self.stage.restore_state(self.snapshot)
        self.echo = None
        self.player.frozen = False

    def replay(self):
        self.echo = EchoCharacter(self.pose, self.frames, self.stage, SPRITES)

    def tick(self, command=IDLE):
        if self.echo is not None and self.echo.recording:
            self.frames.append(command)
            MainCharacter.update(self.echo, DT, command)
        else:
            self.player.update(DT, command)
            if self.echo is not None:
                self.echo.update(DT)
        actors = [self.player]
        if self.echo is not None:
            actors.append(self.echo)
        self.stage.update_mechanisms(actors, DT)
        if self.echo is not None and self.echo.finished:
            self.stage.item_system.drop(self.echo)
            self.echo = None

    def wait(self, ticks):
        for _ in range(ticks):
            self.tick()

    def walk(self, actor, target):
        for _ in range(220):
            if abs(actor.x - target) < 4:
                return
            self.tick(PlayerCommand(move_x=1 if actor.x < target else -1))
        raise AssertionError(f'Could not walk to {target}: {(actor.x, actor.y)}')

    def jump(self, actor, target):
        self.tick(PlayerCommand(move_x=1 if actor.x < target else -1, jump_pressed=True))
        for _ in range(145):
            direction = 0 if abs(actor.x - target) < 4 else 1 if actor.x < target else -1
            self.tick(PlayerCommand(move_x=direction))
            if actor.grounded:
                return
        raise AssertionError(f'Could not land near {target}: {(actor.x, actor.y)}')

    def at_exit(self):
        left, bottom, right, top = self.player.get_collision_box()
        ex_l, ex_b, ex_r, ex_t = self.stage.stage_exits[0].rect
        return self.player.grounded and left < ex_r and right > ex_l and bottom < ex_t and top > ex_b


class Stage24And25Tests(unittest.TestCase):
    def test_terraces_echo_drops_the_key_to_player_path(self):
        run = PuzzleRun(4)
        echo = run.begin_recording()
        run.walk(echo, 210)
        run.jump(echo, 350)
        self.assertAlmostEqual(echo.y, 230, delta=0.5)
        run.walk(echo, 400)
        run.jump(echo, 534)
        self.assertAlmostEqual(echo.y, 292, delta=0.5)
        run.walk(echo, 622)
        run.jump(echo, 765)
        self.assertAlmostEqual(echo.y, 378, delta=0.5)
        run.jump(echo, 563)
        self.assertAlmostEqual(echo.y, 566, delta=0.5)
        run.tick(PlayerCommand(interact_held=True))
        self.assertIs(run.stage.item_system.owner, echo)
        run.walk(echo, 815)
        run.tick(PlayerCommand(item_drop_pressed=True))
        self.assertLess(len(run.frames), 600)
        run.end_recording()
        self.assertEqual(run.stage.item_system.items[0].rect[1], 566)

        run.replay()
        run.walk(run.player, 399)
        run.jump(run.player, 610)
        self.assertEqual(run.player.y, 174)
        run.walk(run.player, 650)
        run.jump(run.player, 812)
        self.assertEqual(run.player.y, 125)
        run.wait(len(run.frames))
        self.assertEqual(run.stage.item_system.items[0].rect[1], 125)
        self.assertFalse(run.stage.key_doors[0].is_open)
        run.walk(run.player, 964)
        run.jump(run.player, 1135)
        self.assertAlmostEqual(run.player.x, 962)
        self.assertAlmostEqual(run.player.y, 125)
        run.walk(run.player, 812)
        run.tick(PlayerCommand(interact_held=True))
        self.assertIs(run.stage.item_system.owner, run.player)
        run.walk(run.player, 964)
        run.wait(32)
        self.assertTrue(run.stage.key_doors[0].is_open)
        run.walk(run.player, 1256)
        self.assertTrue(run.at_exit())

    def test_ferry_echo_changes_stations_while_player_crosses(self):
        run = PuzzleRun(5)
        ferry = run.stage.moving_platforms['ferry']
        gate = run.stage.doors['garden_gate']
        run.walk(run.player, 283)
        run.wait(20)
        self.assertEqual(ferry.rect[0], ferry.start_x)
        echo = run.begin_recording()
        run.wait(240)
        self.assertEqual(ferry.rect[0], ferry.end_x)
        run.jump(echo, 132)
        self.assertEqual(echo.y, 305)
        run.wait(180)
        self.assertTrue(gate.is_open)
        self.assertLess(len(run.frames), 600)
        run.end_recording()
        self.assertEqual(ferry.rect[0], ferry.start_x)
        self.assertFalse(gate.is_open)

        run.walk(run.player, 334)
        run.jump(run.player, 459)
        self.assertEqual(run.player.y, 140)
        run.replay()
        run.wait(185)
        self.assertGreater(run.player.x, 725)
        run.jump(run.player, 923)
        self.assertEqual(run.player.y, 135)
        run.walk(run.player, 999)
        for _ in range(90):
            if gate.is_open:
                break
            run.tick()
        self.assertTrue(gate.is_open)
        run.walk(run.player, 1256)
        self.assertTrue(run.at_exit())
