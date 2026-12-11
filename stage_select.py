import os
from sdl2 import SDL_SetTextureScaleMode, SDL_ScaleModeLinear

from pico2d import (
    SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN, SDL_MOUSEMOTION, SDLK_DOWN,
    SDLK_ESCAPE, SDLK_RETURN, SDLK_SPACE, SDLK_UP, SDLK_LEFT,
    SDLK_RIGHT, load_image,
)

from stage_progress import STAGES_PER_WORLD, WORLD_COUNT, stage_path


class StageSelect:
    WIDTH = 1280
    HEIGHT = 720
    WORLD_NAMES = ('구름 위의 길', '유적 외곽', '유적 내부', '메아리의 중심')
    CARD_X = (176, 484, 792, 1100)
    CARD_Y = 340
    STAGE_LEFT = 56
    STAGE_TOP = 430
    STAGE_STEP_X = 114
    STAGE_STEP_Y = 106
    STAGE_SIZE = 92

    def __init__(self, progress):
        self.progress = progress
        self.images = [load_image(os.path.join('sprite',
                       f'world_{world:02d}_select.png'))
                       for world in range(1, WORLD_COUNT + 1)]
        self.ui = [load_image(os.path.join('sprite', f'select_ui_{i}.png'))
                   for i in range(4)]
        self.dim = load_image(os.path.join('sprite', 'select_dim.png'))
        label_dir = os.path.join('sprite', 'select_labels')
        self.labels = {os.path.splitext(name)[0]: load_image(os.path.join(label_dir, name))
                       for name in os.listdir(label_dir) if name.endswith('.png')}
        for image in self.labels.values():
            SDL_SetTextureScaleMode(image.texture, SDL_ScaleModeLinear)
        self.show_worlds()
        self.world = 1
        self.stage = 1

    def show_worlds(self):
        self.mode = 'world'
        self.reset_focused = False

    def ask_reset(self):
        self.mode = 'reset'
        self.confirm_reset = False

    def show_stages(self, world):
        self.world = world
        self.stage = 1
        self.mode = 'stages'

    def available(self, stage):
        return self.progress.unlocked(self.world, stage) and stage_path(self.world, stage).is_file()

    def hit_test(self, x, y):
        y = self.HEIGHT - y
        if self.mode == 'reset':
            if abs(y - 300) <= 24:
                if abs(x - 548) <= 75:
                    return 'cancel'
                if abs(x - 732) <= 75:
                    return 'reset'
            return None
        if self.mode == 'world':
            if abs(x - 1135) <= 116 and abs(y - 60) <= 25:
                return 'reset'
            for index, center in enumerate(self.CARD_X):
                if center - 142 <= x <= center + 142 and 222 <= y <= 486:
                    return index + 1
            return None
        if 35 <= x <= 202 and 30 <= y <= 72:
            return 'back'
        for stage in range(1, STAGES_PER_WORLD + 1):
            left = self.STAGE_LEFT + ((stage - 1) % 3) * self.STAGE_STEP_X
            bottom = self.STAGE_TOP - ((stage - 1) // 3) * self.STAGE_STEP_Y
            if left <= x <= left + self.STAGE_SIZE and bottom <= y <= bottom + self.STAGE_SIZE:
                return stage
        return None

    def handle_event(self, event):
        if self.mode == 'reset':
            return self._reset_event(event)
        if event.type == SDL_KEYDOWN:
            if event.key == SDLK_ESCAPE:
                if self.mode == 'stages':
                    self.show_worlds()
                else:
                    return ('title',)
            elif self.mode == 'world':
                if event.key in (SDLK_UP, SDLK_DOWN):
                    self.reset_focused = event.key == SDLK_DOWN
                elif self.reset_focused and event.key in (SDLK_RETURN, SDLK_SPACE):
                    self.ask_reset()
                elif event.key == SDLK_LEFT:
                    self.reset_focused = False
                    self.world = max(1, self.world - 1)
                elif event.key == SDLK_RIGHT:
                    self.reset_focused = False
                    self.world = min(WORLD_COUNT, self.world + 1)
                elif event.key in (SDLK_RETURN, SDLK_SPACE):
                    self.show_stages(self.world)
            else:
                if event.key == SDLK_LEFT:
                    self.stage = max(1, self.stage - 1)
                elif event.key == SDLK_RIGHT:
                    self.stage = min(STAGES_PER_WORLD, self.stage + 1)
                elif event.key == SDLK_UP:
                    self.stage = max(1, self.stage - 3)
                elif event.key == SDLK_DOWN:
                    self.stage = min(STAGES_PER_WORLD, self.stage + 3)
                elif event.key in (SDLK_RETURN, SDLK_SPACE) and self.available(self.stage):
                    return ('play', self.world, self.stage)
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            hit = self.hit_test(event.x, event.y)
            if self.mode == 'world':
                if hit is not None:
                    self.reset_focused = hit == 'reset'
                if isinstance(hit, int):
                    self.world = hit
                    if event.type == SDL_MOUSEBUTTONDOWN and event.button == 1:
                        self.show_stages(hit)
                elif hit == 'reset' and event.type == SDL_MOUSEBUTTONDOWN and event.button == 1:
                    self.ask_reset()
            elif self.mode == 'stages':
                if isinstance(hit, int):
                    self.stage = hit
                if event.type == SDL_MOUSEBUTTONDOWN and event.button == 1:
                    if hit == 'back':
                        self.show_worlds()
                    elif isinstance(hit, int) and self.available(hit):
                        return ('play', self.world, hit)
        return None

    def _reset_event(self, event):
        if event.type == SDL_KEYDOWN:
            if event.key == SDLK_ESCAPE:
                self.show_worlds()
            elif event.key in (SDLK_LEFT, SDLK_RIGHT):
                self.confirm_reset = event.key == SDLK_RIGHT
            elif event.key in (SDLK_RETURN, SDLK_SPACE):
                return self._close_reset(self.confirm_reset)
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            hit = self.hit_test(event.x, event.y)
            if hit is not None:
                self.confirm_reset = hit == 'reset'
                if event.type == SDL_MOUSEBUTTONDOWN and event.button == 1:
                    return self._close_reset(self.confirm_reset)

    def _close_reset(self, confirmed):
        self.show_worlds()
        if confirmed:
            self.progress.reset()
            self.world = self.stage = 1
            return ('reset',)

    def draw(self):
        if self.mode in ('world', 'reset'):
            self._draw_worlds()
            if self.mode == 'reset':
                self.dim.draw(640, 360, 1280, 720)
                self.ui[0].draw(640, 355, 610, 370)
                self._label('reset_question', 640, 403, 28, 410)
                self._label('reset_detail', 640, 355, 17, 420)
                self._button('cancel', 548, 300, 168, not self.confirm_reset)
                self._button('reset_yes', 732, 300, 168, self.confirm_reset)
        else:
            self._draw_stages()

    def _draw_worlds(self):
        self.images[self.world - 1].draw(640, 360, 1280, 720)
        self.dim.opacify(.64)
        self.dim.draw(640, 360, 1280, 720)
        self._label('world_select', 160, 639, 34)
        self._label('choose', 210, 591, 20)
        for index, center in enumerate(self.CARD_X):
            world = index + 1
            selected = world == self.world and not self.reset_focused
            self.ui[0].opacify(1.0 if selected else .64)
            self.ui[0].draw(center, 354, 290, 300)
            self.images[index].opacify(1.0 if selected else .72)
            self.images[index].draw(center, 370, 174, 98)
            self.images[index].opacify(1.0)
            self._label(f'world_{world}', center, 300, 18)
            self._label(f'name_{world}', center, 271, 20, 180)
            if not self.progress.unlocked(world, 1):
                self._label('locked', center, 334, 17)
        self.ui[0].opacify(1.0)
        self._label('guide', 235, 66, 16)
        self._button('reset_progress', 1135, 60, 252, self.reset_focused)

    def _button(self, label, x, y, width, focused):
        self.ui[3].opacify(1 if focused else .72)
        self.ui[3].draw(x, y, width, 70)
        self.ui[3].opacify(1)
        self._label(label, x, y, 18, width - 30)

    def _draw_stages(self):
        self.images[self.world - 1].draw(640, 360, 1280, 720)
        self.ui[2].draw(214, 360, 450, 720)
        self._label(f'world_heading_{self.world}', 214, 625, 16)
        self._label(f'name_{self.world}', 214, 585, 28, 270)
        self._label('stage_select', 214, 548, 17)
        for stage in range(1, STAGES_PER_WORLD + 1):
            left = self.STAGE_LEFT + ((stage - 1) % 3) * self.STAGE_STEP_X
            bottom = self.STAGE_TOP - ((stage - 1) // 3) * self.STAGE_STEP_Y
            available = self.available(stage)
            selected = stage == self.stage
            self.ui[1].opacify(1.0 if selected else .60 if available else .38)
            self.ui[1].draw(left + 46, bottom + 46, 104, 104)
            self._label(f'stage_{self.world}_{stage}', left + 46, bottom + 52, 21)
            status = 'cleared' if (self.world, stage) in self.progress.cleared else 'play'
            if not available:
                status = 'locked' if stage_path(self.world, stage).is_file() else 'soon'
            self._label(status, left + 46, bottom + 29, 11)
        self.ui[1].opacify(1.0)
        self.ui[3].draw(118, 51, 185, 72)
        self._label('back', 118, 49, 15, 120)

    def draw_stage_number(self, world, stage):
        image = self.labels[f'stage_{world}_{stage}']
        height = 36
        width = height * image.w / image.h
        image.draw(20 + width / 2, self.HEIGHT - 16 - height / 2, width, height)

    def _label(self, key, x, y, height, max_width=None):
        image = self.labels[key]
        width = height * image.w / image.h
        if max_width is not None and width > max_width:
            height *= max_width / width
            width = max_width
        image.draw(x, y, width, height)
