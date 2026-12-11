import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from game_audio import GameAudio
from game_objects import PressurePlate


class GameAudioTests(unittest.TestCase):
    def test_pause_and_next_stage_keep_the_same_music_cursor(self):
        audio = GameAudio()
        song = Mock()
        audio.music = {'world_1': song, 'world_2': Mock()}
        camera = SimpleNamespace(x=640, width=1280, zoom=1)
        with patch('game_audio.monotonic', side_effect=range(1, 31)):
            for screen in ['game']*5 + ['pause']*3:
                audio.mix(screen, 1, camera)
            self.assertEqual(audio.gain, 24)
            for screen in ('game', 'stage_exit', 'stage_entry', 'game'):
                audio.mix(screen, 1, camera)
            song.repeat_play.assert_called_once()
            for _ in range(6):
                audio.mix('game', 2, camera)
            audio.music['world_2'].repeat_play.assert_called_once()

    def test_held_switch_and_restored_snapshot_make_no_extra_clicks(self):
        audio = GameAudio()
        audio.effects = {'plate_on': Mock()}
        plate = PressurePlate('pad', 'gate', (40, 50, 100, 60))
        stage = SimpleNamespace(pressure_plates=[plate], doors={}, key_doors=[], echo_platforms={},
                                cranks=[], levers=[], wind_zones={}, moving_platforms={},
                                light_plant=None, factory=None, sanctum=None)
        with patch.object(audio, 'play') as play:
            audio.observe(stage, baseline=True)
            plate.is_pressed = True
            audio.observe(stage)
            audio.observe(stage)
            play.assert_called_once_with('plate_on', 70)
            plate.is_pressed = False
            audio.observe(stage, baseline=True)
            audio.observe(stage)
            self.assertEqual(play.call_count, 1)

    def test_silent_device_needs_no_audio_assets(self):
        audio = GameAudio()
        with patch('game_audio.pico.audio_on', False), patch('game_audio.pico.load_music') as load:
            audio.open()
            audio.mix('title', 1, None)
            audio.play('confirm')
            audio.close()
            load.assert_not_called()
