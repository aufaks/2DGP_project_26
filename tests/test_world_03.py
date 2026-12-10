"""Solve the shipping manifests through the game's fixed-tick input path."""
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from pico2d import (SDL_KEYDOWN, SDL_KEYUP, SDLK_a, SDLK_c, SDLK_d, SDLK_e, SDLK_i,
                    SDLK_j, SDLK_k, SDLK_l, SDLK_o, SDLK_p, SDLK_q, SDLK_s,
                    SDLK_SPACE, SDLK_f, SDLK_z)

import game_world
import main
from camera import Camera


class Route:
    def __init__(self):
        self.keys = set()
        self.stationary = set()
        self.f = main.level_map.factory

    @property
    def actor(self):
        return main.echo_team.pilot or main.player

    def events(self, events):
        with patch.object(main, 'get_events', return_value=events):
            main.handle_events()

    def tap(self, key):
        self.events([SimpleNamespace(type=t, key=key) for t in (SDL_KEYDOWN, SDL_KEYUP)])

    def hold(self, *keys):
        keys = set(keys)
        events = [SimpleNamespace(type=SDL_KEYUP, key=k) for k in self.keys-keys]
        events.extend(SimpleNamespace(type=SDL_KEYDOWN, key=k) for k in keys-self.keys)
        if events:
            self.events(events)
        self.keys = keys

    def tick(self, n=1):
        for _ in range(n):
            for i in self.stationary:
                slot = main.echo_team.slots[i]
                if slot.echo is None or slot.echo.remaining_seconds < .08:
                    key = (SDLK_j, SDLK_k)[i]
                    if slot.echo:
                        self.tap(key)
                    self.tap(key)
            main.update_world(main.FIXED_DT)
            if main.screen == 'game_over':
                raise AssertionError(f'Fall at {self.actor.x:.0f}, signals {self.f.live}')
            if main.screen == 'stage_exit':
                return

    def go(self, x, y=None):
        if self.f.operated_by(self.actor):
            self.tap(SDLK_e)
            self.tick()
        for _ in range(1700):
            a = self.actor
            if main.screen == 'stage_exit':
                return
            if abs(a.x-x) < 4:
                self.hold()
                if a.grounded and (y is None or abs(a.y-y)<3):
                    return
            else:
                self.hold(SDLK_d if x>a.x else SDLK_a)
            before = a.x
            self.tick()
            if abs(a.x-before)<.01 and a.grounded and abs(a.x-x)>=4:
                self.tap(SDLK_SPACE)
        raise AssertionError(f'Cannot reach {(x,y)} from {(a.x,a.y)}')

    def pad(self, name, index, start=None):
        x,y = self.f.pads[name]
        self.go(x if start is None else start, y if start is None else self.f.FLOOR)
        self.hold()
        self.tap((SDLK_i, SDLK_o)[index])
        assert main.echo_team.record_index == index
        if start is not None:
            self.go(x,y)
        tape = main.echo_team.slots[index].tape
        self.tick(tape.max_frames-len(tape.frames))
        assert main.echo_team.pilot is None
        self.tap((SDLK_j, SDLK_k)[index])
        if start is None:
            self.stationary.add(index)
        self.tick()

    def power(self, socket):
        items = main.level_map.item_system
        if items.held_for(main.player) is None:
            item = next(i for i in items.items if i.item_id=='cell')
            self.go((item.rect[0]+item.rect[2])/2)
            self.hold(SDLK_e)
            self.tick()
            assert items.held_for(main.player) is item
        self.go(*self.f.sockets[socket])
        self.hold(SDLK_f)
        self.tick()
        self.hold()
        assert socket in self.f.live

    def seat(self, index):
        self.c = self.f.cranes[index]
        self.go(*self.c.console)
        self.tap(SDLK_e)
        self.tick()
        assert self.c.operator is self.actor

    def drive(self, dock):
        target = self.f.docks[dock][0]
        for _ in self.c.docks:
            if abs(self.c.x-target)<1:
                return
            self.hold()
            self.tick()
            self.hold(SDLK_d if self.c.x<target else SDLK_a)
            for _ in range(700):
                self.tick()
                if self.c.destination and abs(self.c.x-self.f.docks[self.c.destination][0])<1:
                    break
            else:
                raise AssertionError(f'{self.c.name} power {self.f.live}, target {dock}')
        assert abs(self.c.x-target)<1

    def lift(self):
        self.hold(SDLK_s)
        for _ in range(700):
            self.tick()
            if self.c.operation:
                break
        else:
            raise AssertionError(f'Winch did not start at {self.c.x}, signals {self.f.live}')
        self.hold()
        for _ in range(700):
            self.tick()
            if not self.c.operation:
                return
        raise AssertionError('Winch lost power')

    def ship(self, origin, dest):
        self.drive(origin)
        cargo = self.f.freight[origin]
        self.lift()
        assert self.c.load == cargo
        self.drive(dest)
        self.lift()
        assert self.f.freight[dest] == cargo
        self.hold()

    def restart_walker(self):
        if main.echo_team.slots[1].echo:
            self.tap(SDLK_k)
        self.tap(SDLK_k)
        for _ in range(500):
            self.tick()
            walker = main.echo_team.slots[1].echo
            if walker and abs(walker.x-self.f.pads['P2'][0]) <= 36:
                return
        raise AssertionError('Second operator failed to reach the protected area')

    def solve(self, n):
        if n==1:
            self.seat(0)
            self.ship('1','2')
            self.pad('P1',0)
        elif n==2:
            self.pad('P1',0)
            self.pad('P2',1)
            self.seat(0)
            self.ship('1','2')
        elif n==3:
            self.pad('P1',0)
            self.seat(0)
            self.ship('2','3')
            self.ship('1','2')
            self.drive('3')
            self.hold()
            self.tap(SDLK_o)
            self.ship('3','1')
            self.tap(SDLK_o)
            assert 'B@3' in self.f.live
            self.go(1590)
            self.tap(SDLK_k)
            self.tick(len(main.echo_team.slots[1].tape.frames))
        elif n==4:
            self.power('V1')
            self.pad('P1',0)
            self.seat(0)
            self.ship('1','2')
            self.seat(1)
            self.ship('2','3')
        elif n==5:
            self.pad('P1',0)
            self.seat(0)
            self.ship('1','3')
            self.go(790)
            self.tap(SDLK_o)
            self.hold(SDLK_d)
            self.tick(200)
            self.hold()
            # During this take the inspection shutter physically stops the actor.
            assert self.actor.x < self.f.inspection['x']-48
            self.tick(400)
            self.tap(SDLK_k)
            self.go(*self.f.pads['ID'])
            self.tick(100)
            assert 'P2' in self.f.live
        elif n==6:
            self.pad('P1',0)
            self.power('V1')
            self.seat(0)
            self.ship('1','3')
            self.power('V2')
            self.seat(1)
            self.ship('5','4')
            self.ship('3','5')
            self.ship('4','3')
            self.power('V1')
            self.seat(0)
            self.ship('3','1')
        elif n==7:
            self.pad('P1',0)
            self.seat(0)
            self.ship('3','2')
            self.ship('1','3')
            self.pad('P2',1)
            self.seat(1)
            self.ship('5','4')
            self.ship('3','5')
            self.go(920)
            self.seat(0)
            # The last shipment removes the bridge. Replay it after crossing.
            self.drive('2')
            self.hold()
            self.tap(SDLK_k)
            self.stationary.remove(1)
            self.tap(SDLK_o)
            self.ship('2','1')
            self.tap(SDLK_o)
            self.go(1800)
            self.tap(SDLK_k)
            self.tick(len(main.echo_team.slots[1].tape.frames))
            self.pad('P2',1)
        elif n==8:
            self.pad('P1',0)
            self.seat(0)
            self.ship('1','3')
            self.ship('2','1')
            self.pad('P2',1,855)
            self.go(1480)
            self.seat(1)
            for origin,dest in [('5','4'),('3','5'),('4','3')]:
                self.restart_walker()
                self.ship(origin,dest)
            self.seat(0)
            self.ship('3','2')
            self.go(1750)
            self.restart_walker()
        elif n==9:
            self.pad('P1',0)
            self.pad('P2',1)
            self.power('V1')
            self.seat(1)
            self.ship('3','4')
            self.seat(0)
            self.ship('1','3')
            self.seat(1)
            self.ship('3','5')
            self.power('V2')
            self.seat(2)
            self.ship('7','6')
            self.ship('5','7')
            self.ship('6','5')
            self.seat(1)
            self.ship('5','3')
            self.power('V1')
            self.seat(0)
            self.ship('3','1')
        self.go(self.f.width-32)
        assert main.screen=='stage_exit', (n, self.f.live, self.f.freight)


class WorldThreeTests(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        for name in ('world_number','stage_number','level_map','stage_background','player',
                     'screen','echo_team','hotkey_keys_down','action_recorder','camera',
                     'saved_player_position','saved_player_recording','saved_stage_state',
                     'saved_player_actor','recording_echo','active_echo','echo_start_preview'):
            stack.enter_context(patch.object(main,name,getattr(main,name)))
        stack.enter_context(patch.object(game_world,'world',[[] for _ in range(6)]))
        for name in ('stage_map.load_image','main_character.load_image','stage_background.load_image'):
            stack.enter_context(patch(name,return_value=SimpleNamespace(w=100,h=100)))
        main.world_number = 3
        main.camera = Camera(1280,720)

    def test_all_manifests_through_input_replay(self):
        for number in range(1,10):
            with self.subTest(stage=number):
                main.stage_number = number
                main.screen = 'game'
                main.reset_world()
                self.assertEqual(len(main.echo_team.slots),2)
                self.assertFalse(main.level_map.factory.exit_open)
                Route().solve(number)

    def test_recording_rollback_and_checkpoint_with_real_item_holder(self):
        main.stage_number, main.screen = 4, 'game'
        main.reset_world()
        route, team, items = Route(), main.echo_team, main.level_map.item_system
        route.tap(SDLK_p)
        route.tap(SDLK_l)
        self.assertIsNone(team.pilot)
        route.tap(SDLK_i)
        route.hold(SDLK_d, SDLK_e)
        route.tick(55)
        route.hold()
        route.tap(SDLK_i)
        route.tap(SDLK_j)
        route.tick(10)
        first = team.slots[0].echo
        pose, cursor = first.capture_pose(), first.frame_index
        self.assertIs(items.owner, first)
        route.tap(SDLK_o)
        route.tap(SDLK_k)
        self.assertIsNone(team.slots[1].echo)
        route.tick(8)
        self.assertGreater(first.frame_index, cursor)
        route.tap(SDLK_j)
        self.assertIsNone(items.owner)
        route.tick(32)
        route.tap(SDLK_o)
        self.assertEqual(first.capture_pose(), pose)
        self.assertEqual(first.frame_index, cursor)
        self.assertIs(team.slots[0].echo, first)
        self.assertIs(items.owner, first)
        route.tap(SDLK_k)
        route.tick(3)
        self.assertTrue(all(slot.echo for slot in team.slots))
        saved_x = first.x
        with patch.object(main.hold_key_tracker, 'ready_keys', return_value=[SDLK_c]):
            route.events([])
        tapes = team.saved_tapes()
        route.tick(65)
        route.tap(SDLK_o)
        route.tick(4)
        for _ in range(2):
            with patch.object(main.hold_key_tracker, 'ready_keys', return_value=[SDLK_z]):
                route.events([])
            self.assertIsNone(team.pilot)
            self.assertFalse(any(s.echo for s in team.slots))
            self.assertEqual(team.saved_tapes(), tapes)
            self.assertEqual(len(items.items), 1)
            left, _, right, _ = items.items[0].rect
            self.assertAlmostEqual((left+right)/2, saved_x)

    def test_tapped_seat_toggles_once_and_replays_without_holding_e(self):
        main.stage_number, main.screen = 1, 'game'
        main.reset_world()
        route, team = Route(), main.echo_team
        crane = route.f.cranes[0]
        route.go(*crane.console)
        route.tap(SDLK_i)
        route.hold(SDLK_e)
        route.tick()
        route.events([SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_e)])
        route.tick()
        self.assertIs(crane.operator, team.pilot)
        route.hold(SDLK_d)
        route.tap(SDLK_SPACE)
        route.tick(16)
        position = crane.x
        self.assertGreater(position, route.f.docks['1'][0])
        self.assertTrue(team.pilot.grounded)
        self.assertAlmostEqual(team.pilot.x, main.player.x)
        route.hold()
        route.tap(SDLK_e)
        route.tick()
        self.assertIsNone(crane.operator)
        route.tap(SDLK_i)
        route.tap(SDLK_j)
        route.tick(18)
        self.assertIs(crane.operator, team.slots[0].echo)
        self.assertAlmostEqual(crane.x, position)
        route.tick()
        self.assertIsNone(crane.operator)

    def test_recording_neutral_room_discards_playback_started_during_take(self):
        main.stage_number, main.screen = 1, 'game'
        main.reset_world()
        route, team = Route(), main.echo_team
        route.tap(SDLK_o)
        route.tick(70)
        route.tap(SDLK_o)
        route.tap(SDLK_i)
        route.tap(SDLK_k)
        route.tick(10)
        self.assertIsNotNone(team.slots[1].echo)
        route.tap(SDLK_i)
        self.assertIsNone(team.slots[1].echo)
        self.assertEqual(len(team.slots[1].tape.frames), 70)

    def test_cell_can_be_unloaded_during_a_take_without_duplicating_it(self):
        main.stage_number, main.screen = 4, 'game'
        main.reset_world()
        route, items = Route(), main.level_map.item_system
        route.go(130)
        route.hold(SDLK_e)
        route.tick()
        route.hold()
        cell = items.held_for(main.player)
        self.assertIsNotNone(cell)
        route.tap(SDLK_i)
        self.assertIs(items.held_for(route.actor), cell)
        route.go(*route.f.sockets['V1'])
        route.hold(SDLK_q)
        route.tick()
        self.assertIsNone(items.held_for(route.actor))
        self.assertIn(cell, items.items)
        self.assertNotIn('V1', route.f.live)
        self.assertIsNone(route.f.socket_hint)
        route.hold(SDLK_e)
        route.tick()
        self.assertIs(items.held_for(route.actor), cell)
        self.assertNotIn('V1', route.f.live)
        self.assertEqual(route.f.socket_hint, 'V1')
        route.hold(SDLK_f)
        route.tick()
        self.assertIn('V1', route.f.live)
        route.tap(SDLK_i)
        self.assertNotIn('V1', route.f.live)
        self.assertIs(items.held_for(main.player), cell)
        self.assertFalse(items.items)

    def test_scanner_follows_decoy_and_only_hurts_body(self):
        main.stage_number, main.screen = 7, 'game'
        main.reset_world()
        route, team, factory = Route(), main.echo_team, main.level_map.factory
        main.player.x = 1950
        route.tap(SDLK_i)
        route.tick(30)
        route.tap(SDLK_i)
        route.tap(SDLK_j)
        echo = team.slots[0].echo
        main.player.x, echo.x = 2250, 1950
        for _ in range(80):
            factory.update([main.player, echo], main.level_map.item_system, main.FIXED_DT)
        self.assertIs(factory.tracked, echo)
        self.assertFalse(factory.hazardous_to(echo))
        self.assertFalse(factory.hazardous_to(main.player))
        route.tap(SDLK_j)
        for _ in range(80):
            main.update_world(main.FIXED_DT)
        self.assertEqual(main.screen, 'game_over')
