from pico2d import (SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP,
                    SDL_MOUSEMOTION, SDLK_DOWN, SDLK_ESCAPE, SDLK_LEFT,
                    SDLK_RETURN, SDLK_RIGHT, SDLK_SPACE, SDLK_UP)
from sdl2 import SDL_SetTextureScaleMode, SDL_ScaleModeLinear

from asset_cache import load_image


def menu_sprite(name):
    image = load_image(f'sprite/{name}.png')
    SDL_SetTextureScaleMode(image.texture, SDL_ScaleModeLinear)
    return image


def draw_label(labels, row, x, y, width=160, height=36, opacity=1):
    row_height = labels.h // 4
    labels.opacify(opacity)
    labels.clip_draw(0, labels.h - (row + 1) * row_height, labels.w, row_height,
                     x, y, width, height)


class SettingsMenu:
    CHANNELS = ('music', 'effects')
    TRACK_Y = (385, 289)
    LEFT, RIGHT = 496, 784
    BACK_Y = 209

    def __init__(self, audio):
        self.audio = audio
        self.labels = menu_sprite('settings_labels')
        self.digits = menu_sprite('settings_digits')
        self.track = menu_sprite('settings_track')
        self.fill = menu_sprite('settings_fill')
        self.knob = menu_sprite('settings_knob')
        self.button = menu_sprite('title_button_source')
        self.panel = menu_sprite('pause_art_0')
        self.dim = menu_sprite('pause_dim')
        self.open('title')

    def open(self, origin):
        self.origin = origin
        self.selected = 0
        self.dragging = None

    def row_at(self, x, y):
        for i, track_y in enumerate(self.TRACK_Y):
            if self.LEFT - 12 <= x <= self.RIGHT + 12 and abs(y - track_y) <= 20:
                return i
        if abs(x - 640) <= 116 and abs(y - self.BACK_Y) <= 24:
            return 2
        return None

    def drag_to(self, x):
        value = (x - self.LEFT) * 100 / (self.RIGHT - self.LEFT)
        self.audio.set_volume(self.CHANNELS[self.dragging], value)

    def handle_event(self, event):
        if event.type == SDL_KEYDOWN:
            if event.key == SDLK_ESCAPE:
                return 'back'
            if self.dragging is not None:
                return
            if event.key in (SDLK_UP, SDLK_DOWN):
                self.selected = (self.selected + (1 if event.key == SDLK_DOWN else -1)) % 3
            elif self.selected == 2 and event.key in (SDLK_RETURN, SDLK_SPACE):
                return 'back'
            elif self.selected < 2 and event.key in (SDLK_LEFT, SDLK_RIGHT):
                key = self.CHANNELS[self.selected]
                self.audio.set_volume(key, self.audio.volumes[key] + (5 if event.key == SDLK_RIGHT else -5))
                if key == 'effects':
                    self.audio.play('confirm')
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            if event.type != SDL_MOUSEMOTION and event.button != 1:
                return
            if self.dragging is not None:
                self.drag_to(event.x)
                if event.type == SDL_MOUSEBUTTONUP:
                    if self.CHANNELS[self.dragging] == 'effects':
                        self.audio.play('confirm')
                    self.dragging = None
                return
            row = self.row_at(event.x, 720 - event.y)
            if row is not None:
                self.selected = row
                if event.type == SDL_MOUSEBUTTONDOWN:
                    if row == 2:
                        return 'back'
                    self.dragging = row
                    self.drag_to(event.x)

    def draw_value(self, value, y, opacity):
        step = 13
        self.digits.opacify(opacity)
        for i, char in enumerate(reversed(f'{value}%')):
            index = '0123456789%'.index(char)
            h = self.digits.h // 11
            self.digits.clip_draw(0, self.digits.h - (index + 1) * h, self.digits.w, h,
                                  self.RIGHT - i * step - 5, y, 18, 25)

    def draw(self):
        self.dim.opacify(0.72)
        self.dim.draw(640, 360, 1280, 720)
        self.panel.draw(640, 358, 565, 535)
        draw_label(self.labels, 0, 640, 480, 211, 48)
        for i, (key, y) in enumerate(zip(self.CHANNELS, self.TRACK_Y)):
            opacity = 1 if self.selected == i else 0.72
            draw_label(self.labels, i + 1, self.LEFT + 40, y + 32, 124, 28, opacity)
            value = self.audio.volumes[key]
            self.draw_value(value, y + 32, opacity)
            self.track.draw(640, y, 300, 18)
            width = (self.RIGHT - self.LEFT) * value / 100
            if value:
                self.fill.opacify(opacity)
                self.fill.clip_draw(0, 0, round(self.fill.w * value / 100), self.fill.h,
                                    self.LEFT + width / 2, y, width, 8)
            self.knob.opacify(opacity)
            size = 26 if i == self.selected else 21
            self.knob.draw(self.LEFT + width, y, size, size)
        opacity = 1 if self.selected == 2 else 0.68
        self.button.opacify(opacity)
        self.button.draw(640, self.BACK_Y, 260, 78)
        draw_label(self.labels, 3, 640, self.BACK_Y + 1, 138, 31, opacity)
