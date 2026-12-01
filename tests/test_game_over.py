import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pico2d import SDLK_z

from action_recorder import ActionRecorder
import game_world
import main


class CheckpointMap:
    player_spawn = (80, 82)
    pixel_width = 1280
    pixel_height = 720
    background_path = 'background.png'
    camera_zoom = 1.0

    def __init__(self):
        self.restored_state = None
        self.item_system = SimpleNamespace(owner=None)

    def capture_state(self):
        return {'checkpoint': 'stage start'}

    def restore_state(self, state):
        self.restored_state = state
        self.item_system.owner = state.get('owner')


class GameOverTests(unittest.TestCase):
    def test_player_below_map_enters_game_over(self):
        player = SimpleNamespace(
            sprite_top=lambda: -1,
            pressed_keys={1},
            _pending_command=object(),
            _jump_pressed=True,
        )
        stage = SimpleNamespace()
        with patch.object(main, 'player', player), \
                patch.object(main, 'level_map', stage), \
                patch.object(main, 'active_echo', None), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(main, 'game_over_elapsed', 0.0), \
                patch.object(main, 'stop_recording') as stop_recording, \
                patch.object(game_world, 'update'):
            main.update_world(1 / 60)

            self.assertEqual(main.screen, 'game_over')
            self.assertEqual(main.game_over_elapsed, 0.0)
            self.assertFalse(player.pressed_keys)
            self.assertIsNone(player._pending_command)
            self.assertFalse(player._jump_pressed)
            stop_recording.assert_called_once_with()

    def test_character_visible_below_collision_box_does_not_trigger_game_over(self):
        player = SimpleNamespace(sprite_top=lambda: 5, x=100, y=-70,
                                 DRAW_SIZE=96, FRAME_FOOT_OFFSET=24,
                                 FRAME_HEIGHT=254, get_collision_box=lambda: (82, -70, 118, -10))
        stage = SimpleNamespace(pixel_width=1280, pixel_height=720,
                                stage_exits=(), update_mechanisms=Mock())
        with patch.object(main, 'player', player), \
                patch.object(main, 'level_map', stage), \
                patch.object(main, 'active_echo', None), \
                patch.object(main, 'recording_echo', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(game_world, 'update'):
            main.update_world(1 / 60)
            self.assertEqual(main.screen, 'game')

    def test_game_over_waits_then_restarts_current_stage(self):
        with patch.object(main, 'screen', 'game_over'), \
                patch.object(
                    main,
                    'game_over_elapsed',
                    main.GAME_OVER_DURATION - 0.01,
                ), \
                patch.object(main, 'reset_world') as reset_world:
            main.update_world(0.02)

            reset_world.assert_called_once_with(
                keep_recording=True,
                preserve_checkpoint=True,
            )
            self.assertEqual(main.screen, 'game')
            self.assertEqual(main.game_over_elapsed, 0.0)

    def test_game_over_keeps_checkpoint_available_for_z_restore(self):
        saved_position = (321, 456)
        saved_player_actor = object()
        saved_stage_state = {'checkpoint': 'C save', 'owner': saved_player_actor}
        recorder = ActionRecorder()
        saved_recording = recorder.snapshot()
        stage = CheckpointMap()
        player = SimpleNamespace(
            x=stage.player_spawn[0],
            y=stage.player_spawn[1],
            capture_position=Mock(return_value=stage.player_spawn),
            restore_position=Mock(),
            DRAW_SIZE=96,
            FRAME_FOOT_OFFSET=24,
            FRAME_HEIGHT=254,
        )

        with patch.object(main, 'player', None), \
                patch.object(main, 'level_map', None), \
                patch.object(main, 'action_recorder', recorder), \
                patch.object(main, 'saved_player_position', saved_position), \
                patch.object(main, 'saved_player_recording', saved_recording), \
                patch.object(main, 'saved_stage_state', saved_stage_state), \
                patch.object(main, 'saved_player_actor', saved_player_actor), \
                patch.object(main, 'saved_echo_position', None), \
                patch.object(main, 'saved_echo_stage_state', None), \
                patch.object(main, 'screen', 'game'), \
                patch.object(main, 'StageMap', return_value=stage), \
                patch.object(main, 'StageBackground'), \
                patch.object(main.main_character, 'MainCharacter', return_value=player), \
                patch.object(main.camera, 'follow'), \
                patch.object(main, 'add_echo_start_preview'), \
                patch.object(game_world, 'add_object'), \
                patch.object(main.hold_key_tracker, 'ready_keys', return_value=[SDLK_z]), \
                patch.object(main, 'get_events', return_value=[]), \
                patch.object(recorder, 'restore') as restore_recording:
            main.reset_world(keep_recording=True, preserve_checkpoint=True)

            self.assertEqual(main.saved_player_position, saved_position)
            self.assertIs(main.saved_player_recording, saved_recording)
            self.assertIs(main.saved_stage_state, saved_stage_state)
            self.assertIs(main.saved_player_actor, saved_player_actor)

            main.handle_events()

            player.restore_position.assert_called_once_with(saved_position)
            self.assertIs(stage.restored_state, saved_stage_state)
            self.assertIs(stage.item_system.owner, player)
            restore_recording.assert_called_once_with(saved_recording)

    def test_game_over_effect_is_rendered(self):
        effect = SimpleNamespace(draw=Mock(), shake_offset=Mock(return_value=(3, -2)))
        with patch.object(main, 'screen', 'game_over'), \
                patch.object(main, 'game_over_effect', effect), \
                patch.object(main, 'clear_game_canvas'), \
                patch.object(main, 'update_canvas'), \
                patch.object(game_world, 'render') as render:
            main.render_world()

            render_camera = render.call_args.args[0]
            self.assertEqual(render_camera.world_to_screen(640, 360),
                             (643, 358))
            effect.draw.assert_called_once_with(
                main.camera.width,
                main.camera.height,
                main.game_over_elapsed,
                main.screen_edge_effect,
            )


if __name__ == '__main__':
    unittest.main()
