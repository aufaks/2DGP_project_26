import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pico2d import (
    SDL_KEYDOWN, SDL_KEYUP, SDLK_i, SDLK_o, SDLK_p, SDLK_j, SDLK_k, SDLK_l,
    SDLK_RIGHT, SDLK_c, SDLK_z,
)

import game_world
import main
from action_recorder import ActionRecorder
from game_commands import ActorPose, PlayerCommand
from main_character import MainCharacter


class FlatMap:
    echo_unlocked = True
    pixel_width = 1280
    pixel_height = 720
    stage_exits = ()

    def is_supported(self, *args):
        return True

    def move_actor(self, x, y, width, height, dx, dy):
        return x + dx, y, True, False

    def update_mechanisms(self, actors, dt):
        self.actors = tuple(actors)


class FallingMap(FlatMap):
    def is_supported(self, *args):
        return False

    def move_actor(self, x, y, width, height, dx, dy):
        return x + dx, y + dy, False, False


class StatefulMap(FlatMap):
    def __init__(self):
        self.state = 'saved'

    def capture_state(self):
        return self.state

    def restore_state(self, state):
        self.state = state


class RecordingControlTests(unittest.TestCase):
    def test_all_recording_hotkeys_toggle_the_current_recording(self):
        image = SimpleNamespace()
        stage = FlatMap()
        player = MainCharacter(x=200, y=136, collision_map=stage,
                               sprite_images=(image, image, image))
        recorder = ActionRecorder()
        layers = [[] for _ in range(6)]
        layers[3].append(player)

        with patch.object(main, 'player', player), \
                patch.object(main, 'level_map', stage), \
                patch.object(main, 'action_recorder', recorder), \
                patch.object(main, 'active_echo', None), \
                patch.object(main, 'active_echo_hotkey', None), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'recording_hotkey', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(main, 'hotkey_keys_down', set()), \
                patch.object(game_world, 'world', layers), \
                patch.object(main, 'get_events') as events, \
                patch.object(main, 'add_echo_start_preview'):
            for key, palette_index in ((SDLK_i, 0), (SDLK_o, 1), (SDLK_p, 2)):
                events.return_value = [SimpleNamespace(type=SDL_KEYDOWN, key=key)]
                main.handle_events()
                self.assertTrue(recorder.is_recording)
                self.assertEqual(main.recording_echo.palette_index, palette_index)

                events.return_value = [
                    SimpleNamespace(type=SDL_KEYUP, key=key),
                    SimpleNamespace(type=SDL_KEYDOWN, key=key),
                ]
                main.handle_events()
                self.assertFalse(recorder.is_recording)
                self.assertIsNone(main.recording_echo)

    def test_all_playback_hotkeys_toggle_their_playback(self):
        image = SimpleNamespace()
        stage = FlatMap()
        player = MainCharacter(x=200, y=136, collision_map=stage,
                               sprite_images=(image, image, image))
        recorder = ActionRecorder()
        recorder.start(player)
        recorder.record(PlayerCommand())
        recorder.stop()
        layers = [[] for _ in range(6)]
        layers[3].append(player)

        with patch.object(main, 'player', player), \
                patch.object(main, 'level_map', stage), \
                patch.object(main, 'action_recorder', recorder), \
                patch.object(main, 'active_echo', None), \
                patch.object(main, 'active_echo_hotkey', None), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(main, 'hotkey_keys_down', set()), \
                patch.object(game_world, 'world', layers), \
                patch.object(main, 'get_events') as events:
            for key, palette_index in ((SDLK_j, 0), (SDLK_k, 1), (SDLK_l, 2)):
                events.return_value = [SimpleNamespace(type=SDL_KEYDOWN, key=key)]
                main.handle_events()
                echo = main.active_echo
                self.assertIsNotNone(echo)
                self.assertEqual(echo.palette_index, palette_index)
                self.assertIn(echo, layers[3])

                other_key = next(
                    candidate for candidate in (SDLK_j, SDLK_k, SDLK_l)
                    if candidate != key
                )
                events.return_value = [SimpleNamespace(type=SDL_KEYDOWN, key=other_key)]
                main.handle_events()
                self.assertIs(main.active_echo, echo)

                events.return_value = [
                    SimpleNamespace(type=SDL_KEYUP, key=other_key),
                    SimpleNamespace(type=SDL_KEYUP, key=key),
                    SimpleNamespace(type=SDL_KEYDOWN, key=key),
                ]
                main.handle_events()
                self.assertIsNone(main.active_echo)
                self.assertNotIn(echo, layers[3])
                self.assertTrue(recorder.has_recording)

    def test_c_and_z_save_and_restore_stage_object_state(self):
        actor = Mock()
        stage = StatefulMap()
        with patch.object(main, 'player', actor), \
                patch.object(main, 'level_map', stage), \
                patch.object(main, 'active_echo', None), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'saved_player_position', (10, 20)), \
                patch.object(main, 'saved_player_recording', None), \
                patch.object(main, 'saved_stage_state', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(main, 'get_events', return_value=[]), \
                patch.object(main.hold_key_tracker, 'ready_keys',
                             side_effect=[[SDLK_c], [SDLK_z]]):
            main.handle_events()
            stage.state = 'changed'

            main.handle_events()

        self.assertEqual(stage.state, 'saved')

    def test_restore_recovers_saved_recording_and_removes_later_echo(self):
        recorder = ActionRecorder()
        original_pose = ActorPose(100, 136, False, 0, True)
        new_pose = ActorPose(500, 136, False, 0, True)
        actor = Mock()
        actor.capture_position.return_value = (100, 136)
        actor.capture_pose.return_value = original_pose
        recorder.start(actor)
        recorder.record(PlayerCommand(move_x=1))
        recorder.stop()
        old_preview, later_preview, active = object(), object(), object()
        layers = [[], [], [old_preview], [active], [], []]
        with patch.object(main, 'player', actor), \
                patch.object(main, 'action_recorder', recorder), \
                patch.object(main, 'active_echo', active), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'echo_start_preview', old_preview), \
                patch.object(main, 'saved_player_position', None), \
                patch.object(main, 'saved_player_recording', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(game_world, 'world', layers), \
                patch.object(main, 'get_events', return_value=[]), \
                patch.object(main.hold_key_tracker, 'ready_keys', side_effect=[[SDLK_c], [SDLK_z], [SDLK_z]]), \
                patch.object(main, 'add_echo_start_preview') as add_preview:
            main.handle_events()
            actor.capture_pose.return_value = new_pose
            recorder.start(actor)
            recorder.record(PlayerCommand(move_x=-1))
            recorder.stop()
            layers[2] = [later_preview]
            main.echo_start_preview = later_preview
            main.handle_events()
            actor.restore_position.assert_called_with((100, 136))
            self.assertEqual(recorder.start_pose, original_pose)
            self.assertEqual(recorder.frames, [PlayerCommand(move_x=1)])
            self.assertIsNone(main.active_echo)
            self.assertNotIn(active, layers[3])
            self.assertNotIn(later_preview, layers[2])
            add_preview.assert_called_once()
            recorder.frames.append(PlayerCommand())
            main.handle_events()
            self.assertEqual(recorder.frames, [PlayerCommand(move_x=1)])

    def test_restore_without_explicit_save_returns_to_stage_start(self):
        recorder = ActionRecorder()
        actor = Mock()
        stage = StatefulMap()
        actor.capture_position.return_value = (10, 20)
        actor.capture_pose.return_value = ActorPose(10, 20, False, 0, True)
        stage_start_recording = recorder.snapshot()
        with patch.object(main, 'player', actor), \
                patch.object(main, 'level_map', stage), \
                patch.object(main, 'action_recorder', recorder), \
                patch.object(main, 'active_echo', None), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'echo_start_preview', None), \
                patch.object(main, 'saved_player_position', (10, 20)), \
                patch.object(main, 'saved_player_recording', stage_start_recording), \
                patch.object(main, 'saved_stage_state', 'stage start'), \
                patch.object(main, 'screen', 'game'), \
                patch.object(main, 'get_events', return_value=[]), \
                patch.object(main.hold_key_tracker, 'ready_keys', return_value=[SDLK_z]), \
                patch.object(main, 'add_echo_start_preview'):
            stage.state = 'changed'
            recorder.start(actor)
            recorder.record(PlayerCommand(move_x=1))
            recorder.stop()
            main.handle_events()
            actor.restore_position.assert_called_once_with((10, 20))
            self.assertFalse(recorder.has_recording)
            self.assertIsNone(recorder.start_pose)
            self.assertEqual(stage.state, 'stage start')

    def test_recording_always_rewinds_stage_and_keeps_real_save_separate(self):
        stage = StatefulMap()
        images = (SimpleNamespace(),) * 3
        actor = MainCharacter(x=200, y=136, collision_map=stage, sprite_images=images)
        recorder = ActionRecorder()
        layers = [[], [], [], [actor], [], []]
        with patch.object(main, 'player', actor), patch.object(main, 'level_map', stage), \
             patch.object(main, 'action_recorder', recorder), \
             patch.object(main, 'recording_echo', None), \
             patch.object(main, 'recording_stage_state', None), \
             patch.object(main, 'echo_start_preview', None), \
             patch.object(main, 'saved_echo_position', None), \
             patch.object(main, 'saved_echo_stage_state', None), \
             patch.object(main, 'saved_stage_state', 'real checkpoint'), \
             patch.object(main, 'screen', 'game'), \
             patch.object(game_world, 'world', layers), \
             patch.object(main, 'get_events', return_value=[]), \
             patch.object(main.hold_key_tracker, 'ready_keys', return_value=[SDLK_c]):
            main.start_recording()
            stage.state = 'changed during recording'
            main.handle_events()
            self.assertEqual(main.saved_echo_stage_state, 'changed during recording')
            self.assertEqual(main.saved_stage_state, 'real checkpoint')
            main.stop_recording()
            self.assertEqual(stage.state, 'saved')
            self.assertIsNone(main.saved_echo_stage_state)

    def test_body_stays_put_while_echo_records_then_replays(self):
        image = SimpleNamespace()
        sprites = (image, image, image)
        stage = FlatMap()
        player = MainCharacter(x=200, y=136, collision_map=stage,
                               sprite_images=sprites)
        recorder = ActionRecorder(max_duration_seconds=3 / 60, fixed_dt=1 / 60)
        layers = [[] for _ in range(6)]
        layers[3].append(player)

        with patch.object(main, 'player', player), \
                patch.object(main, 'level_map', stage), \
                patch.object(main, 'action_recorder', recorder), \
                patch.object(main, 'active_echo', None), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(game_world, 'world', layers), \
                patch.object(main, 'get_events') as events:
            main.hotkey_keys_down.clear()
            main.hold_key_tracker.reset()
            self.addCleanup(main.hotkey_keys_down.clear)
            events.return_value = [SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_i)]
            main.handle_events()
            self.assertTrue(player.frozen)
            self.assertIn(main.recording_echo, layers[3])
            self.assertEqual(main.recording_echo.palette_index, 0)
            self.assertEqual(main.recording_echo.x, player.x)

            events.return_value = [SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_RIGHT)]
            main.handle_events()
            for _ in range(2):
                main.update_world(1 / 60)
            self.assertEqual(player.x, 200)
            self.assertEqual(player.animation_time, 0)
            self.assertGreater(player.freeze_effect_time, 0)
            self.assertGreater(main.recording_echo.x, 200)
            self.assertIn(main.recording_echo, stage.actors)

            main.update_world(1 / 60)  # recording automatically ends
            self.assertIsNone(main.recording_echo)
            self.assertFalse(player.frozen)
            self.assertEqual(player.x, 200)
            self.assertEqual(len(recorder.frames), 3)
            self.assertTrue(all(frame.move_x == 1 for frame in recorder.frames))

            events.return_value = [
                SimpleNamespace(type=SDL_KEYUP, key=SDLK_i),
                SimpleNamespace(type=SDL_KEYUP, key=SDLK_RIGHT),
                SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_j),
            ]
            main.handle_events()
            self.assertIsNotNone(main.active_echo)
            main.update_world(1 / 60)
            self.assertGreater(main.active_echo.x, 200)
            self.assertEqual(player.x, 200)

    def test_falling_player_pauses_and_resumes_after_recording(self):
        image = SimpleNamespace()
        sprites = (image, image, image)
        stage = FallingMap()
        player = MainCharacter(x=200, y=200, collision_map=stage,
                               sprite_images=sprites)
        recorder = ActionRecorder(max_duration_seconds=1, fixed_dt=1 / 60)
        layers = [[] for _ in range(6)]
        layers[3].append(player)

        with patch.object(main, 'player', player), \
                patch.object(main, 'level_map', stage), \
                patch.object(main, 'action_recorder', recorder), \
                patch.object(main, 'active_echo', None), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(game_world, 'world', layers), \
                patch.object(main, 'get_events') as events:
            main.hotkey_keys_down.clear()
            main.hold_key_tracker.reset()
            self.addCleanup(main.hotkey_keys_down.clear)
            events.return_value = [SimpleNamespace(type=SDL_KEYDOWN, key=SDLK_i)]
            main.handle_events()
            self.assertFalse(player.grounded)
            self.assertTrue(player.frozen)

            initial_y = player.y
            events.return_value = []
            for _ in range(3):
                main.update_world(1 / 60)

            self.assertEqual(player.y, initial_y)
            self.assertEqual(player.velocity_y, 0)
            self.assertEqual(player.x, 200)
            self.assertEqual(player.animation_time, 0)
            main.stop_recording()
            self.assertFalse(player.frozen)
            player.update(1 / 60)
            self.assertLess(player.y, initial_y)


if __name__ == '__main__':
    unittest.main()
