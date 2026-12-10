import os
from sdl2 import SDL_SetTextureScaleMode, SDL_ScaleModeLinear

from pico2d import (
    SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION, SDLK_DOWN,
    SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE, SDLK_UP,
    load_image,
)


class PauseMenu:
    WIDTH = 1280
    HEIGHT = 720
    PANEL_LEFT = 390
    PANEL_BOTTOM = 180
    PANEL_RIGHT = 890
    PANEL_TOP = 540
    BUTTON_LEFT = 460
    BUTTON_RIGHT = 820
    BUTTON_HEIGHT = 56
    BUTTON_BOTTOMS = (381, 313, 245, 177)
    ACTIONS = ('continue', 'restart', 'stage_select', 'title')

    def __init__(self):
        self.dim = load_image(os.path.join('sprite', 'pause_dim.png'))
        self.panel = load_image(os.path.join('sprite', 'pause_art_0.png'))
        self.heading = load_image(os.path.join('sprite', 'pause_heading.png'))
        self.button = load_image(os.path.join('sprite', 'title_button_source.png'))
        self.labels = load_image(os.path.join('sprite', 'pause_button_labels.png'))
        for image in (self.heading, self.button, self.labels):
            SDL_SetTextureScaleMode(image.texture, SDL_ScaleModeLinear)
        self.selected = 0

    def button_at(self, x, y):
        y = self.HEIGHT - y
        for index, bottom in enumerate(self.BUTTON_BOTTOMS):
            if (self.BUTTON_LEFT <= x <= self.BUTTON_RIGHT
                    and bottom <= y <= bottom + self.BUTTON_HEIGHT):
                return index
        return None

    def handle_event(self, event):
        if event.type == SDL_KEYDOWN:
            if event.key == SDLK_ESCAPE:
                return 'continue'
            if event.key in (SDLK_UP, SDLK_DOWN):
                direction = -1 if event.key == SDLK_UP else 1
                self.selected = (self.selected + direction) % len(self.ACTIONS)
            elif event.key in (SDLK_RETURN, SDLK_SPACE):
                return self.ACTIONS[self.selected]
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            index = self.button_at(event.x, event.y)
            if index is not None:
                self.selected = index
                if event.type == SDL_MOUSEBUTTONDOWN and event.button == 1:
                    return self.ACTIONS[index]
        return None

    def draw(self):
        self.dim.opacify(0.72)
        self.dim.draw(self.WIDTH / 2, self.HEIGHT / 2, self.WIDTH, self.HEIGHT)
        self.panel.draw(640, 365, 560, 540)
        self.heading.draw(640, 478, 240, 70)
        x = (self.BUTTON_LEFT + self.BUTTON_RIGHT) / 2
        label_height = self.labels.h // len(self.ACTIONS)
        for index, bottom in enumerate(self.BUTTON_BOTTOMS):
            opacity = 1.0 if index == self.selected else 0.62
            y = bottom + self.BUTTON_HEIGHT / 2
            self.button.opacify(opacity)
            self.button.draw(x, y, 380, 90)
            self.labels.opacify(opacity)
            self.labels.clip_draw(
                0, self.labels.h - (index + 1) * label_height,
                self.labels.w, label_height, x, y + 2,
                self.labels.w // 4, label_height // 4,
            )
