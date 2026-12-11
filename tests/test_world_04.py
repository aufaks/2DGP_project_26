"""Walk and solve the sanctums through the same input and fixed ticks as play."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import (SDL_KEYDOWN, SDL_KEYUP, SDLK_a, SDLK_d, SDLK_e, SDLK_f,
                    SDLK_i, SDLK_j, SDLK_k, SDLK_l, SDLK_o, SDLK_p, SDLK_q, SDLK_SPACE)

import game_world
import main
from camera import Camera


class Pilgrimage:
    record = (SDLK_i, SDLK_o, SDLK_p)
    replay = (SDLK_j, SDLK_k, SDLK_l)

    @property
    def actor(self):
        return main.echo_team.pilot or main.player

    def key(self, key, down):
        event = SimpleNamespace(type=SDL_KEYDOWN if down else SDL_KEYUP, key=key)
        with patch.object(main, 'get_events', return_value=[event]):
            main.handle_events()

    def tap(self, key):
        self.key(key, True)
        self.key(key, False)

    def ticks(self, n=1):
        for _ in range(n):
            main.update_world(main.FIXED_DT)
            assert main.screen in ('game', 'stage_exit'), (self.actor.x, self.actor.y, main.screen)
            if main.screen == 'stage_exit':
                break

    def go(self, x):
        key = SDLK_d if x > self.actor.x else SDLK_a
        self.key(key, True)
        for _ in range(1400):
            if abs(self.actor.x-x) < 4 or main.screen == 'stage_exit':
                break
            old = self.actor.x
            self.ticks()
            if abs(old-self.actor.x) < .01 and self.actor.grounded:
                self.tap(SDLK_SPACE)
        else:
            raise AssertionError(('blocked', self.actor.x, self.actor.y, x))
        self.key(key, False)

    def land(self):
        for _ in range(160):
            self.ticks()
            if main.screen == 'stage_exit' or self.actor.grounded:
                return
        raise AssertionError('no landing')

    def stand(self, slot, x, *, chime=False, align=False, trace_from=None):
        if main.echo_team.slots[slot].echo:
            self.tap(self.replay[slot])
        self.go(x if trace_from is None else trace_from)
        self.land()
        self.tap(self.record[slot])
        assert main.echo_team.pilot is not None
        if chime:
            self.tap(SDLK_SPACE)
        if align:
            self.key(SDLK_e, True)
        if trace_from is not None:
            self.go(x)
        self.ticks(380)
        if align:
            self.key(SDLK_e, False)
        self.tap(self.record[slot])
        self.ticks()

    def play(self, *slots):
        for slot in slots:
            if main.echo_team.slots[slot].echo:
                self.tap(self.replay[slot])
            self.tap(self.replay[slot])
        self.ticks()

    def use(self, key):
        self.key(key, True)
        self.ticks()
        self.key(key, False)

    def portal(self, x):
        self.go(x)
        self.land()
        self.use(SDLK_e)

    def seam(self, left):
        width = main.level_map.pixel_width
        self.go(23 if left else width-23)
        key = SDLK_a if left else SDLK_d
        self.key(key, True)
        self.ticks(5)
        self.key(key, False)
        assert self.actor.x > width-80 if left else self.actor.x < 80

    def fall(self, edge, target):
        self.go(edge + 27)
        self.land()
        assert abs(self.actor.x-target) < 8, (self.actor.x, self.actor.y, target)

    def collect(self, x, name):
        self.go(x)
        self.land()
        self.use(SDLK_e)
        assert main.level_map.item_system.held_for(self.actor).item_id == name

    def drop(self, x):
        self.go(x)
        self.use(SDLK_q)

    def cast(self, x, destination):
        self.go(x)
        self.land()
        self.key(SDLK_d if destination > x else SDLK_a, True)
        self.ticks()
        self.key(SDLK_d if destination > x else SDLK_a, False)
        self.use(SDLK_f)
        self.use(SDLK_e)
        assert abs(self.actor.x-destination) < 4, (self.actor.x, destination)

    def courier(self, slot, pickup, altar):
        self.go(pickup)
        self.tap(self.record[slot])
        self.key(SDLK_e, True)
        self.ticks(24)
        self.go(altar)
        self.key(SDLK_e, False)
        self.ticks(60)
        self.tap(self.record[slot])
        self.ticks()

    def light(self, name, x, *slots):
        self.go(x)
        self.land()
        self.play(*slots)
        for _ in range(240):
            if name in main.level_map.sanctum.lit:
                return
            self.ticks()
        raise AssertionError((name, self.actor.capture_position(), main.level_map.sanctum.awake))

    def solve(self, n):
        if n == 1:
            self.stand(0, 195)
            self.portal(360)
            self.stand(1, 1280)
            self.play(0)
            self.portal(1460)
            self.light('conjunction', 1735, 0, 1)
        elif n == 2:
            self.stand(0, 335, chime=True)
            self.fall(530, 1200)
            self.stand(1, 1200)
            self.go(1460)
            self.land()
            self.tap(SDLK_SPACE)
            self.light('noon', 1690, 0, 1)
        elif n == 3:
            self.portal(385)
            self.courier(2, 1450, 1760)
            self.portal(1260)
            self.collect(230, 'prism')
            self.drop(595)
            self.light('offering', 520, 2)
            self.portal(385)
        elif n == 4:
            self.stand(0, 380)
            self.seam(True)
            self.stand(1, 1720, align=True)
            self.stand(2, 2310, chime=True)
            self.light('orbit', 2510, 0, 1, 2)
        elif n == 5:
            self.stand(0, 330)
            self.collect(205, 'wand')
            self.cast(535, 1190)
            self.light('first', 1470, 0)
            self.stand(1, 1640)
            self.cast(1620, 2390)
            self.light('second', 2760, 1)
        elif n == 6:
            self.collect(210, 'prism')
            self.drop(510)
            self.stand(0, 400)
            self.fall(630, 1220)
            self.stand(1, 1220, chime=True)
            self.light('tide', 1510, 1)
            self.collect(1430, 'prism')
            self.stand(1, 1760, align=True)
            self.play(1)
            self.drop(1650)
            self.fall(1820, 2370)
            self.courier(2, 2440, 2650)
            self.light('vessel', 2650, 0, 1, 2)
        elif n == 7:
            self.stand(0, 455)
            self.fall(640, 1230)
            self.stand(1, 1460, trace_from=1350)
            self.light('map', 1645, 0, 1)
            self.fall(1790, 255)
            self.go(600)
            self.play(0)
            self.fall(640, 2440)
            self.stand(2, 2640)
            self.portal(2820)
            self.go(600)
            self.play(0, 1, 2)
            self.fall(640, 2440)
            self.light('destiny', 2440, 0, 1, 2)
        elif n == 8:
            self.stand(0, 465)
            self.stand(1, 240, chime=True)
            self.seam(True)
            self.collect(3330, 'wand')
            self.seam(False)
            self.play(0)
            self.cast(525, 1290)
            self.drop(1350)
            self.collect(1590, 'prism')
            self.drop(1810)
            self.collect(1350, 'wand')
            self.cast(1810, 2740)
            self.drop(2615)
            self.courier(2, 2925, 3310)
            self.light('archive', 3310, 1, 2)
            self.ticks(100)
            self.stand(2, 3200, align=True)
            self.portal(2740)
            self.light('return', 1950, 0, 1, 2)
            self.portal(1814)
        elif n == 9:
            self.collect(255, 'prism')
            self.drop(545)
            self.stand(0, 415)
            self.fall(700, 1250)
            self.stand(1, 1250, chime=True)
            self.light('sky', 1610, 0, 1)
            self.stand(1, 1740)
            self.collect(1430, 'wand')
            self.cast(1680, 2450)
            self.drop(2390)
            self.courier(2, 2570, 2990)
            self.light('meridian', 2990, 1, 2)
            self.ticks(80)
            self.collect(2990, 'prism')
            self.stand(2, 2800, trace_from=2680)
            self.play(2)
            self.drop(2880)
            self.collect(2390, 'wand')
            self.cast(2630, 3820)
            self.drop(3740)
            self.collect(3980, 'prism')
            self.go(4440)
            self.play(0, 1)
            self.ticks(45)
            assert 'heart' not in main.level_map.sanctum.lit
            self.light('heart', 4440, 0, 1, 2)
        assert main.level_map.sanctum.exit_open
        self.go(main.level_map.pixel_width - 28)
        if main.screen != 'stage_exit':
            self.land()
        assert main.screen == 'stage_exit'


class WorldFourTests(unittest.TestCase):
    def setUp(self):
        for key in ('world_number', 'stage_number', 'screen', 'player', 'echo_team',
                    'level_map', 'stage_background', 'camera', 'action_recorder',
                    'saved_player_actor', 'saved_stage_state', 'saved_player_position',
                    'saved_player_recording', 'hotkey_keys_down'):
            self.enterContext(patch.object(main, key, getattr(main, key)))
        self.enterContext(patch.object(game_world, 'world', [[] for _ in range(6)]))
        for module in ('stage_map', 'stage_background', 'main_character'):
            self.enterContext(patch(module+'.load_image', return_value=SimpleNamespace(w=80,h=80)))
        main.camera = Camera(1280, 720)

    def test_replay_casts_with_the_real_wand_and_restore_rewinds_the_portals(self):
        main.world_number, main.stage_number, main.screen = 4, 5, 'game'
        main.reset_world()
        route, team, room = Pilgrimage(), main.echo_team, main.level_map.sanctum
        route.go(205)
        route.tap(SDLK_p)
        route.collect(205, 'wand')
        route.cast(540, 1190)
        route.ticks(20)
        route.tap(SDLK_p)
        self.assertFalse(room.cast_pair)
        route.play(2)
        route.ticks(120)
        self.assertEqual(room.cast_pair[1], (1190, 148))
        route.portal(540)
        route.collect(1190, 'wand')
        saved = room.cast_pair
        team.save()
        route.cast(1160, 400)
        self.assertNotEqual(saved, room.cast_pair)
        team.restore()
        self.assertEqual(room.cast_pair, saved)
        self.assertEqual(main.player.capture_position(), (1190, 148))
        team.restore(death=True)
        self.assertFalse(room.cast_pair)
        self.assertTrue(team.slots[2].tape.has_recording)

    def test_all_nine_routes_through_recorded_input(self):
        for n in range(1, 10):
            with self.subTest(stage=n):
                main.world_number, main.stage_number, main.screen = 4, n, 'game'
                main.reset_world()
                self.assertFalse(main.level_map.sanctum.exit_open)
                Pilgrimage().solve(n)
