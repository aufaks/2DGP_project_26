import os

from asset_cache import load_image
from sdl2 import SDL_SetTextureColorMod


class StageBackground:
    def __init__(self, width, height, image_path=None, tint=None):
        sprite_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            'sprite',
        )
        self.image = load_image(str(image_path or os.path.join(sprite_dir, 'Background_Stage.png')))
        self.width = width
        self.height = height
        self.tint = tint

    def update(self, dt):
        pass

    def draw(self, camera=None):
        draw_x = self.width / 2
        draw_y = self.height / 2
        draw_width = self.width
        draw_height = self.height

        if camera is not None:
            draw_x, draw_y = camera.world_to_screen(draw_x, draw_y)
            draw_width = camera.transform_size(draw_width)
            draw_height = camera.transform_size(draw_height)
            if self.width / self.height > 1.80:
                # Let the foreground scroll across a slower, undistorted backdrop.
                draw_width = max(camera.width, draw_height * self.image.w / self.image.h)
                travel = max(1, self.width - camera.width / camera.zoom)
                fraction = (camera.x - camera.width / (2 * camera.zoom)) / travel
                draw_x = draw_width / 2 - fraction * (draw_width - camera.width)

        if self.tint is not None:
            SDL_SetTextureColorMod(self.image.texture, *self.tint)
        try:
            self.image.draw(draw_x, draw_y, draw_width, draw_height)
        finally:
            if self.tint is not None:
                SDL_SetTextureColorMod(self.image.texture, 255, 255, 255)
