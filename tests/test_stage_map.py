import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import SDL_KEYDOWN, SDLK_e

import game_world
from echo_team import EchoTeam
from main_character import MainCharacter

from game_objects import (
    Crank, Door, EchoDevice, EchoPlatform, MovingPlatform, PressurePlate,
    StageExit,
)
from stage_map import StageMap
from stage_progress import next_stage, stage_path


class StageMapTests(unittest.TestCase):
    def test_stage_can_use_its_world_background_registry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'backgrounds.json').write_text(
                json.dumps({'stage_01': 'world2_background.png'}), encoding='utf-8')
            stage_file = root / 'stage_01.json'
            stage_file.write_text(json.dumps({'size': [1280, 720],
                                              'player_spawn': [80, 100],
                                              'collision_rects': []}), encoding='utf-8')
            with patch('stage_map.load_image'):
                stage = StageMap(stage_file)
            self.assertEqual(stage.background_path, (root / 'world2_background.png').resolve())

    def test_stage_loads_and_has_ground(self):
        with patch('stage_map.load_image'):
            stage = StageMap(stage_path(1, 1))
        self.assertEqual((stage.pixel_width, stage.pixel_height), (1280, 720))
        self.assertEqual(stage.player_spawn, (95, 149))
        self.assertTrue(stage.is_supported(120, 149, 36))
        self.assertTrue(stage.echo_unlocked)
        self.assertEqual(next_stage(1, 9), (2, 1))
        self.assertEqual(next_stage(3, 9), (4, 1))
        self.assertIsNone(next_stage(4, 9))

    def test_third_slot_replays_portal_press_once_and_rewinds_after_recording(self):
        dt = 1 / 60
        with patch('stage_map.load_image'), patch('main_character.load_image'), \
                patch.object(game_world, 'world', [[] for _ in range(6)]):
            stage = StageMap(stage_path(4, 1))
            entrance, destination = next(iter(stage.portals.destinations.items()))
            body = MainCharacter(x=entrance[0], y=entrance[1], collision_map=stage)
            team = EchoTeam(body, stage, 3, dt)
            game_world.add_object(body, 3)
            team.record(2)
            team.pilot.handle_event(SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_e))
            for _ in range(5):
                team.tick(dt)
                self.assertEqual(team.pilot.capture_position(), destination)
            team.finish()
            self.assertEqual(body.capture_position(), entrance)
            team.play(2)
            for _ in range(4):
                team.tick(dt)
                self.assertEqual(team.slots[2].echo.capture_position(), destination)
                self.assertEqual(body.capture_position(), entrance)

    def test_custom_objects_and_slopes(self):
        data = {
            'size': [1280, 720],
            'background': 'back.png',
            'player_spawn': [96, 160],
            'collision_rects': [[0, 0, 1280, 160]],
            'slopes': [[320, 160, 352, 192, 'SlopeUpRight']],
            'images': [],
            'objects': [
                {'id': 'gate', 'type': 'Door', 'rect': [600, 160, 640, 320]},
                {'id': 'sensor', 'type': 'PressurePlate',
                 'target_id': 'gate', 'rect': [250, 148, 310, 160]},
                {'id': 'device', 'type': 'EchoDevice',
                 'rect': [90, 160, 130, 200]},
                {'id': 'exit', 'type': 'StageExit',
                 'rect': [1100, 160, 1200, 260]},
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'stage.json'
            path.write_text(json.dumps(data), encoding='utf-8')
            with patch('stage_map.load_image'):
                stage = StageMap(path)
        self.assertTrue(stage.echo_unlocked)
        self.assertEqual(stage.echo_devices, [])
        self.assertEqual(stage._slope_surface_at(336), 176)
        self.assertEqual(len(stage.stage_exits), 1)
        self.assertIn(stage.doors['gate'].rect, stage.solid_rects)

    def test_capture_and_restore_dynamic_object_state(self):
        stage = StageMap.__new__(StageMap)
        stage.animation_time = 12.5
        stage.echo_notice_seconds = 0.4
        stage.doors = {'door': Door('door', (0, 0, 10, 10))}
        stage.pressure_plates = [PressurePlate('plate', 'door', (0, 0, 10, 10))]
        stage.echo_platforms = {'echo': EchoPlatform('echo', (10, 0, 20, 10))}
        stage.moving_platforms = {
            'moving': MovingPlatform('moving', (20, 0, 30, 10), 50, 5),
        }
        stage.cranks = [Crank('crank', (30, 0, 40, 10), 'moving')]
        stage.wind_zones = {}
        stage.stage_exits = [StageExit('exit', (40, 0, 50, 10))]
        stage.echo_devices = [EchoDevice('device', (50, 0, 60, 10))]
        stage.platform_rects = []
        saved = stage.capture_state()

        stage.animation_time = 30
        stage.echo_notice_seconds = 0
        stage.doors['door'].is_open = True
        stage.doors['door'].pressed_count = 1
        stage.pressure_plates[0].is_pressed = True
        stage.echo_platforms['echo'].active = True
        stage.echo_platforms['echo'].animation_time = 9
        stage.moving_platforms['moving'].rect = (40, 0, 50, 10)
        stage.cranks[0].active = True
        stage.cranks[0].nearby = True
        stage.cranks[0].angle = 1.5
        stage.stage_exits[0].animation_time = 7
        stage.echo_devices[0].collected = True

        stage.restore_state(saved)

        self.assertEqual(stage.animation_time, 12.5)
        self.assertEqual(stage.echo_notice_seconds, 0.4)
        self.assertFalse(stage.doors['door'].is_open)
        self.assertEqual(stage.doors['door'].pressed_count, 0)
        self.assertFalse(stage.pressure_plates[0].is_pressed)
        self.assertFalse(stage.echo_platforms['echo'].active)
        self.assertEqual(stage.echo_platforms['echo'].animation_time, 0)
        self.assertEqual(stage.moving_platforms['moving'].rect, (20, 0, 30, 10))
        self.assertFalse(stage.cranks[0].active)
        self.assertFalse(stage.cranks[0].nearby)
        self.assertEqual(stage.cranks[0].angle, 0)
        self.assertEqual(stage.stage_exits[0].animation_time, 0)
        self.assertFalse(stage.echo_devices[0].collected)
        self.assertEqual(stage.platform_rects, [(20, 0, 30, 10)])

    def test_actor_can_fall_below_a_gap_in_the_map(self):
        stage = StageMap.__new__(StageMap)
        stage.pixel_width = 1280
        stage.pixel_height = 720
        stage.collision_rects = []
        stage.platform_rects = []
        stage.doors = {}
        stage.slope_tiles = []

        x, y, grounded, _ = stage.move_actor(120, 1, 36, 60, 0, -10)

        self.assertEqual((x, y), (120, -9))
        self.assertFalse(grounded)

    def test_actor_can_leave_top_and_bottom_edges_but_not_side_edges(self):
        stage = StageMap.__new__(StageMap)
        stage.pixel_width = 1280
        stage.pixel_height = 720
        stage.collision_rects = []
        stage.platform_rects = []
        stage.doors = {}
        stage.slope_tiles = []

        _, above_map, _, _ = stage.move_actor(120, 690, 36, 60, 0, 40)
        _, below_map, _, _ = stage.move_actor(120, 5, 36, 60, 0, -10)
        left_edge, _, _, _ = stage.move_actor(20, 300, 36, 60, -30, 0)
        right_edge, _, _, _ = stage.move_actor(1260, 300, 36, 60, 30, 0)

        self.assertEqual(above_map, 730)
        self.assertEqual(below_map, -5)
        self.assertEqual(left_edge, 18)
        self.assertEqual(right_edge, 1262)


if __name__ == '__main__':
    unittest.main()
