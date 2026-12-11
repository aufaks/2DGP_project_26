import os
from sdl2 import SDL_SetTextureScaleMode, SDL_ScaleModeLinear

from pico2d import (
    SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION, SDLK_DOWN,
    SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE, SDLK_UP, SDLK_c,
    load_image,
)


class TitleScreen:
    WIDTH = 1280
    HEIGHT = 720
    BUTTON_LEFT = 1000
    BUTTON_RIGHT = 1212
    BUTTON_HEIGHT = 52
    BUTTON_BOTTOMS = (286, 220, 154, 88)
    ACTIONS = ('resume', 'start', 'settings', 'quit')

    def __init__(self, progress):
        self.progress = progress
        self.background = load_image(os.path.join('sprite', 'title_screen.png'))
        self.buttons = (
            load_image(os.path.join('sprite', 'title_button_resume.png')),
            load_image(os.path.join('sprite', 'title_button_0.png')),
            load_image(os.path.join('sprite', 'title_button_settings.png')),
            load_image(os.path.join('sprite', 'title_button_1.png')),
        )
        self.unlock_label = load_image(os.path.join('sprite', 'select_labels', 'all_open.png'))
        for button in (*self.buttons, self.unlock_label):
            SDL_SetTextureScaleMode(button.texture, SDL_ScaleModeLinear)
        self.focus_default()

    def focus_default(self):
        self.selected = 0 if self.progress.resume_stage else 1

    def button_at(self, x, y):
        # SDL mouse coordinates start at the top; pico2d drawing starts at the bottom.
        y = self.HEIGHT - y
        for index, bottom in enumerate(self.BUTTON_BOTTOMS):
            if (self.BUTTON_LEFT <= x <= self.BUTTON_RIGHT
                    and bottom <= y <= bottom + self.BUTTON_HEIGHT):
                if index == 0 and not self.progress.resume_stage:
                    return None
                return index
        return None

    def handle_event(self, event):
        if event.type == SDL_KEYDOWN:
            if event.key == SDLK_c:
                return 'unlock_all'
            if event.key == SDLK_ESCAPE:
                return 'quit'
            if event.key in (SDLK_UP, SDLK_DOWN):
                self.selected = (self.selected + (1 if event.key == SDLK_DOWN else -1)) % len(self.ACTIONS)
                if self.selected == 0 and not self.progress.resume_stage:
                    self.selected = 1 if event.key == SDLK_DOWN else len(self.ACTIONS) - 1
            elif event.key in (SDLK_RETURN, SDLK_SPACE):
                return self.ACTIONS[self.selected]
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            index = self.button_at(event.x, event.y)
            if index is not None:
                self.selected = index
                if event.type == SDL_MOUSEBUTTONDOWN and event.button == 1:
                    return self.ACTIONS[index]
        return None

    def draw(self, *, background_only=False):
        self.background.draw(self.WIDTH // 2, self.HEIGHT // 2,
                             self.WIDTH, self.HEIGHT)
        if background_only:
            return
        if self.progress.all_open:
            self.unlock_label.draw(1106, 48, 176, 20)
        for index, bottom in enumerate(self.BUTTON_BOTTOMS):
            if index == 0 and not self.progress.resume_stage:
                continue
            selected = index == self.selected
            button = self.buttons[index]
            button.opacify(1.0 if selected else 0.68)
            button.draw((self.BUTTON_LEFT + self.BUTTON_RIGHT) / 2,
                        bottom + self.BUTTON_HEIGHT / 2, 244, 82)
            button.opacify(1.0)
