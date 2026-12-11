from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from pico2d import (SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP,
                    SDL_MOUSEMOTION, SDLK_DOWN, SDLK_ESCAPE, SDLK_LEFT, SDLK_RETURN)

import main
from game_audio import GameAudio
from pause_menu import PauseMenu
from settings_menu import SettingsMenu
from title_screen import TitleScreen


class SettingsTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'prefs' / 'audio.json'
        self.audio = GameAudio(self.path)
        self.menu = SettingsMenu.__new__(SettingsMenu)
        self.menu.audio = self.audio
        self.menu.open('title')

    def test_mouse_drags_outside_track_and_releases(self):
        y = 720 - self.menu.TRACK_Y[0]
        for kind, x, mouse_y, expected in (
                (SDL_MOUSEBUTTONDOWN, 640, y, 50),
                (SDL_MOUSEMOTION, 0, 0, 0),
                (SDL_MOUSEBUTTONUP, 1200, 719, 100),
                (SDL_MOUSEMOTION, 640, y, 100)):
            self.menu.handle_event(SimpleNamespace(type=kind, button=1, x=x, y=mouse_y))
            self.assertEqual(self.audio.volumes, {'music': expected, 'effects': 100})

    def test_both_settings_buttons_return_to_the_opening_menu(self):
        for origin, cls in [('title', TitleScreen), ('pause', PauseMenu)]:
            parent = cls.__new__(cls)
            parent.selected = cls.ACTIONS.index('settings')
            events = [SimpleNamespace(type=SDL_KEYDOWN, key=key) for key in
                      (SDLK_RETURN, SDLK_DOWN, SDLK_LEFT, SDLK_ESCAPE)]
            with patch.object(main, 'settings_menu', self.menu), patch.object(main, 'sound', self.audio), \
                    patch.object(main, 'screen', origin), patch.object(main, 'get_events', return_value=events), \
                    patch.object(main, 'title_screen' if origin == 'title' else 'pause_menu', parent):
                main.handle_events()
                self.assertEqual(self.menu.origin, origin)
                self.assertEqual(main.screen, origin)
        restored = GameAudio(self.path)
        with patch('game_audio.pico.audio_on', False):
            restored.open()
        self.assertEqual(restored.volumes, {'music': 100, 'effects': 90})

    def test_mute_updates_playing_channels_and_future_effects(self):
        self.audio.music['title'] = song = Mock()
        self.audio.track = 'title'
        self.audio.effects['confirm'] = Mock()
        self.audio.channel_gains[7] = 22
        with patch('game_audio.Mix_Volume') as volume, patch('game_audio.Mix_Playing', return_value=0), \
                patch('game_audio.Mix_SetPanning'), patch('game_audio.Mix_PlayChannel'):
            self.audio.set_volume('effects', 0)
            volume.assert_called_once_with(7, 0)
            self.audio.play('confirm')
            volume.assert_called_with(0, 0)
            song.set_volume.assert_not_called()
            self.audio.set_volume('music', 0)
            song.set_volume.assert_called_once_with(0)
