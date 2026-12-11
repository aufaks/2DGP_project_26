import math
from game_audio import sound

from pico2d import draw_circle, draw_line, draw_rectangle
from pico2d import pico2d as pico2d_core
from sdl2 import SDL_BLENDMODE_BLEND, SDL_SetRenderDrawBlendMode, SDL_SetTextureColorMod


def _screen_rect(rect, camera):
    left, bottom, right, top = rect
    if camera is None:
        return left, bottom, right, top

    left, bottom = camera.world_to_screen(left, bottom)
    right, top = camera.world_to_screen(right, top)
    return round(left), round(bottom), round(right), round(top)


def _draw_sprite(image, rect, camera, width, height, bottom_offset=0):
    left, bottom, right, _ = rect
    center_x = (left + right) / 2
    center_y = bottom + bottom_offset + height / 2
    if camera is not None:
        center_x, center_y = camera.world_to_screen(center_x, center_y)
        width = camera.transform_size(width)
        height = camera.transform_size(height)
    image.clip_composite_draw(0, 0, image.w, image.h, 0, '',
                              center_x, center_y, width, height)


def _draw_signal_marks(left, bottom, right, size, count):
    color = (119, 226, 237) if count == 1 else (231, 173, 246)
    for index in range(count):
        x = (left + right) / 2 + (index - (count - 1) / 2) * size * 2
        draw_rectangle(x - size / 2, bottom, x + size / 2, bottom + size,
                       *color, filled=True)


class EchoDevice:
    """Non-solid pickup that unlocks echo recording and playback."""

    def __init__(self, object_id, rect, interaction_range=64.0):
        self.object_id = object_id
        self.rect = rect
        self.interaction_range = interaction_range
        self.collected = False

    def can_collect(self, actor):
        if self.collected:
            return False
        left, bottom, right, top = self.rect
        al, ab, ar, at = actor.get_collision_box()
        dx, dy = max(left - ar, al - right, 0), max(bottom - at, ab - top, 0)
        return dx * dx + dy * dy <= self.interaction_range ** 2

    def collect(self, actor):
        if not self.can_collect(actor):
            return False
        self.collected = True
        return True

    def draw(self, camera=None):
        if self.collected:
            return
        if getattr(self, 'image', None) is not None:
            _draw_sprite(self.image, self.rect, camera, 76, 96)
            return
        left, bottom, right, top = _screen_rect(self.rect, camera)
        w, h = right - left, top - bottom
        draw_rectangle(left, bottom, right, bottom + h * .22,
                       114, 119, 145, filled=True)
        draw_rectangle(left + w * .12, bottom + h * .22,
                       right - w * .12, bottom + h * .34,
                       225, 220, 202, filled=True)
        draw_rectangle(left + w * .20, bottom + h * .49,
                       right - w * .20, top, 28, 85, 112, filled=True)
        draw_rectangle(left + w * .30, bottom + h * .58,
                       right - w * .30, top - h * .09,
                       77, 229, 246, filled=True)


class RunePortals:
    WIDTH = 132
    REACH = 48

    def __init__(self, pairs, image, prompt):
        self.destinations = {}
        for first, second in pairs:
            a, b = tuple(first), tuple(second)
            if a == b or a in self.destinations or b in self.destinations:
                raise ValueError('Each portal must have one distinct partner')
            self.destinations[a], self.destinations[b] = b, a
        self.image = image
        self.prompt = prompt
        self.nearby = None

    def update(self, actors, dt, extra_pairs=(), items=None):
        self.nearby = None
        travelers = []
        destinations = self.destinations
        if extra_pairs:
            destinations = dict(destinations)
            for first, second in extra_pairs:
                a, b = tuple(first), tuple(second)
                destinations[a], destinations[b] = b, a
        for actor in actors:
            if actor.frozen or not actor.grounded:
                continue
            for x, y in destinations:
                if abs(actor.x - x) > self.REACH or abs(actor.y - y) > 2:
                    continue
                if dt > 0 and actor.last_command.interact_pressed:
                    if items and not items.held_for(actor) and items.pickup(actor):
                        sound.play('pickup', actor.x)
                        break
                    sound.play('portal', actor.x)
                    x, y = destinations[x, y]
                    actor.x, actor.y = x, y
                    actor.velocity_y = actor.wind_velocity_x = 0
                    travelers.append(actor)
                if not getattr(actor, 'is_echo', False) or actor.recording:
                    self.nearby = (x, y)
                break
        return travelers

    def draw(self, camera, extra_pairs=()):
        height = self.WIDTH * self.image.h / self.image.w
        extra_ends = {tuple(point) for pair in extra_pairs for point in pair}
        for x, y in self.destinations.keys() | extra_ends:
            base = (x, y, x, y)
            tint = (255, 161, 222) if (x, y) in extra_ends else (255, 255, 255)
            SDL_SetTextureColorMod(self.image.texture, *tint)
            try:
                _draw_sprite(self.image, base, camera, self.WIDTH, height)
            finally:
                SDL_SetTextureColorMod(self.image.texture, 255, 255, 255)
            if self.nearby == (x, y):
                px, py = x, y + height + 23
                size = 38
                if camera:
                    px, py = camera.world_to_screen(px, py)
                    size = camera.transform_size(size)
                self.prompt.clip_draw(501, 243, 534, 541, px, py, size, size)


class StageExit:
    def __init__(self, object_id, rect, style='arch'):
        self.object_id = object_id
        self.rect = rect
        self.style = style
        self.animation_time = 0.0

    def update(self, dt):
        self.animation_time += max(0.0, dt)

    def draw(self, camera=None):
        if self.style == 'particles' and getattr(self, 'stage_image', None) is not None:
            image = self.stage_image
            _, bottom, right, top = self.rect
            glow = getattr(self, 'glow_image', None)
            emphasized = getattr(self, 'emphasized', False)
            if glow is not None:
                x, y, width, height = right - 145, (bottom + top) / 2, 290, 210
                if camera is not None:
                    x, y = camera.world_to_screen(x, y)
                    width = camera.transform_size(width)
                    height = camera.transform_size(height)
                glow.opacify((.78 if emphasized else .48) + .04 * math.sin(self.animation_time * 1.5))
                try:
                    glow.draw(x, y, width, height)
                finally:
                    glow.opacify(1.0)
            # Particles emerge from the right edge and drift into the stage.
            for index in range(13 if emphasized else 9):
                phase = (self.animation_time * (0.24 + index * .012) + index * .139) % 1.0
                x = right + 8 - phase * (110 if emphasized else 80)
                y = bottom + 18 + (index % 5) * (top - bottom - 36) / 4
                y += 5 * math.sin(phase * 6.28 + index)
                size = (34 if emphasized else 28) + (index % 3) * 6
                if camera is not None:
                    x, y = camera.world_to_screen(x, y)
                    size = camera.transform_size(size)
                opacity = (.98 if emphasized else .72) * math.sin(math.pi * phase)
                image.opacify(max(0.0, opacity))
                crop = min(image.w, image.h) // 2
                image.clip_draw((image.w - crop) // 2, (image.h - crop) // 2,
                                crop, crop, x, y, size, size)
            image.opacify(1.0)
            return
        if getattr(self, 'stage_image', None) is not None:
            left, bottom, right, top = self.rect
            x, y, width, height = right - 240, bottom + 85, 480, 300
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            self.stage_image.opacify(.65 + .10 * math.sin(self.animation_time * 2))
            try:
                self.stage_image.draw(x, y, width, height)
            finally:
                self.stage_image.opacify(1.0)
            return
        if self.style == 'wall_glow':
            left, bottom, right, top = _screen_rect(self.rect, camera)
            SDL_SetRenderDrawBlendMode(pico2d_core.renderer, SDL_BLENDMODE_BLEND)
            pulse = (math.sin(self.animation_time * 2.4) + 1.0) * 0.5
            glow_x = right - max(7, (right - left) // 24)
            center_y = (bottom + top) / 2
            for radius, alpha in ((54, 14), (37, 22), (22, 31)):
                draw_circle(glow_x - 15, center_y, radius,
                            113, 243, 205, alpha, filled=True)
            # A broken fissure scatters light onto the wall instead of forming a doorway.
            segments = ((.10, .21, -2, 3), (.24, .36, 1, 5),
                        (.42, .49, -1, 3), (.57, .72, 2, 5),
                        (.76, .87, -1, 3), (.92, .97, 1, 2))
            for start, end, offset, width in segments:
                y1 = bottom + (top - bottom) * start
                y2 = bottom + (top - bottom) * end
                x1 = glow_x + offset
                draw_rectangle(x1 - width, y1, x1 + width, y2,
                               126, 246, 207, int(105 + 42 * pulse),
                               filled=True)
                draw_line(x1 - width, y1 + 2, x1 + width, y2 - 2,
                          237, 255, 242, int(155 + 65 * pulse))
            # Soft pools and short rays point along the ledge toward the light.
            for dx, dy, radius in ((-48, -10, 10), (-27, 6, 7), (-68, 16, 5)):
                draw_circle(glow_x + dx, center_y + dy, radius,
                            138, 248, 213, 30, filled=True)
            for offset in (-35, -13, 14, 32):
                y = center_y + offset * (top - bottom) / 105
                draw_line(glow_x - 55, y - 5, glow_x - 11, y,
                          147, 245, 210, int(32 + 24 * pulse))
            SDL_SetRenderDrawBlendMode(pico2d_core.renderer, 0)
            return
        if getattr(self, 'image', None) is not None:
            _draw_sprite(self.image, self.rect, camera, 116, 112)
            return
        left, bottom, right, top = _screen_rect(self.rect, camera)
        w, h = right - left, top - bottom
        for edge in (left, right - w * .17):
            draw_rectangle(edge, bottom, edge + w * .17, top - h * .16,
                           110, 109, 137, filled=True)
            draw_rectangle(edge + w * .06, bottom + h * .12,
                           edge + w * .11, top - h * .22, 120, 218, 223, filled=True)
        draw_rectangle(left, top - h * .22, right, top - h * .10,
                       219, 212, 196, filled=True)
        draw_rectangle(left + w * .34, top - h * .16, right - w * .34, top,
                       95, 193, 207, filled=True)


class Door:
    def __init__(self, object_id, rect, required_plates=1, latch=False, signal_marks=0,
                 hold_if_occupied=True):
        self.object_id = object_id
        self.rect = rect
        self.is_open = False
        self.required_plates = required_plates
        self.latch = latch
        self.pressed_count = 0
        self.signal_marks = signal_marks
        self.hold_if_occupied = hold_if_occupied

    def update(self, activated, actors):
        self.pressed_count = int(activated)
        occupied = any(self._overlaps_actor(actor) for actor in actors)
        self.is_open = (self.pressed_count >= self.required_plates
                        or (self.is_open and (self.latch or (occupied and self.hold_if_occupied))))

    def _overlaps_actor(self, actor):
        left, bottom, right, top = self.rect
        actor_left, actor_bottom, actor_right, actor_top = \
            actor.get_collision_box()
        return (
            actor_right > left
            and actor_left < right
            and actor_top > bottom
            and actor_bottom < top
        )

    def draw(self, camera=None):
        if getattr(self, 'images', None) is not None:
            sprite = self.images[1 if self.is_open else 0]
            left, bottom, right, top = _screen_rect(self.rect, camera)
            height = self.rect[3] - self.rect[1]
            width = height * sprite.w / sprite.h
            _draw_sprite(sprite, self.rect, camera, width, height)
            _draw_signal_marks(left, top - 4, right, 3, self.signal_marks)
            if not self.is_open and self.required_plates > 1:
                spacing = (right - left) / (self.required_plates + 1)
                for index in range(self.required_plates):
                    x = left + spacing * (index + 1)
                    color = ((100, 220, 147) if index < self.pressed_count
                             else (232, 179, 84))
                    draw_rectangle(x - 2, top - 14, x + 2, top - 8,
                                   *color, filled=True)
            return
        left, bottom, right, top = _screen_rect(self.rect, camera)
        draw_rectangle(left, bottom, right, top, 57, 48, 65, filled=True)
        _draw_signal_marks(left, top - 4, right, 3, self.signal_marks)

        if self.is_open:
            draw_rectangle(
                left + 5, bottom, right - 5, top - 5,
                24, 31, 45, filled=True,
            )
            draw_rectangle(
                left + 5, bottom, right - 5, bottom + 8,
                119, 147, 161, filled=True,
            )
            return

        draw_rectangle(
            left + 5, bottom + 5, right - 5, top - 5,
            137, 82, 61, filled=True,
        )
        draw_rectangle(
            left + 10, bottom + 5, left + 13, top - 5,
            183, 122, 82, filled=True,
        )
        draw_rectangle(
            right - 15, bottom + 5, right - 12, top - 5,
            183, 122, 82, filled=True,
        )
        draw_rectangle(
            right - 13, bottom + (top - bottom) / 2,
            right - 9, bottom + (top - bottom) / 2 + 4,
            245, 204, 105, filled=True,
        )
        if self.required_plates > 1:
            spacing = (right - left) / (self.required_plates + 1)
            for index in range(self.required_plates):
                x = left + spacing * (index + 1)
                color = (100, 220, 147) if index < self.pressed_count else (232, 179, 84)
                draw_rectangle(x - 2, top - 14, x + 2, top - 8, *color, filled=True)


class PressurePlate:
    def __init__(self, object_id, target_id, rect, style='standard',
                 requires_echo=False, extra_target_ids=()):
        self.object_id = object_id
        self.target_ids = (target_id, *extra_target_ids)
        self.rect = rect
        self.is_pressed = False
        self.signal_marks = 0
        self.style = style
        self.requires_echo = requires_echo
        self.images = None
        self.tint = None
        self.echo_badge = None

    def update(self, actors):
        left, _, right, top = self.rect
        self.is_pressed = any(
            actor.grounded
            and (not self.requires_echo or getattr(actor, 'is_echo', False))
            and abs(actor.get_collision_box()[1] - top) <= 1
            and actor.get_collision_box()[2] > left
            and actor.get_collision_box()[0] < right
            for actor in actors
        )

    def draw(self, camera=None):
        if self.echo_badge is not None:
            left, _, right, top = self.rect
            _draw_sprite(self.echo_badge, (left, top, right, top), camera, 28, 28,
                         bottom_offset=8)
        if self.images is not None:
            idle, pressed = self.images
            sprite = pressed if self.is_pressed else idle
            if self.tint:
                SDL_SetTextureColorMod(sprite.texture, *self.tint)
            width = self.rect[2] - self.rect[0] + 20
            if self.style == 'inset':
                width = self.rect[2] - self.rect[0]
                bottom_offset = self.rect[3] - self.rect[1] - 6
                _draw_sprite(sprite, self.rect, camera,
                             width, width * sprite.h / sprite.w, bottom_offset)
            elif self.style == 'echo_pad':
                _draw_sprite(sprite, self.rect, camera,
                             width, width * sprite.h / sprite.w, -21)
            else:
                _draw_sprite(sprite, self.rect, camera,
                             width, 30 * sprite.h / idle.h, -10)
            if self.tint:
                SDL_SetTextureColorMod(sprite.texture, 255, 255, 255)
            left, bottom, right, _ = _screen_rect(self.rect, camera)
            _draw_signal_marks(left, bottom + 2, right, 4, self.signal_marks)
            return
        left, bottom, right, top = _screen_rect(self.rect, camera)
        draw_rectangle(left, bottom, right, top, 48, 55, 71, filled=True)
        if self.is_pressed:
            color = (100, 220, 147)
        else:
            color = (232, 179, 84)
        draw_rectangle(
            left + 3, bottom + 2, right - 3, top - 2,
            *color, filled=True,
        )
        _draw_signal_marks(left, bottom + 2, right, 4, self.signal_marks)


class EchoPlatform:
    """A translucent stepping stone that exists while an echo holds a plate."""

    def __init__(self, object_id, rect):
        self.object_id = object_id
        self.rect = tuple(rect)
        self.active = False
        self.animation_time = 0.0

    def update(self, active, dt):
        self.active = bool(active)
        self.animation_time += max(0.0, dt)

    def draw(self, camera=None):
        if getattr(self, 'image', None) is not None:
            inactive_image = getattr(self, 'inactive_image', None)
            image = inactive_image if not self.active and inactive_image else self.image
            width = self.rect[2] - self.rect[0]
            height = width * image.h / image.w
            # The walking surface sits 60% up from the bottom of the artwork.
            bottom_offset = self.rect[3] - self.rect[1] - height * .60
            if self.active:
                # Deepen the blue so the translucent platform reads against bright clouds.
                SDL_SetTextureColorMod(image.texture, 105, 190, 255)
            if inactive_image is None:
                image.opacify(.95 if self.active else .17)
            try:
                _draw_sprite(image, self.rect, camera, width, height, bottom_offset)
            finally:
                if inactive_image is None:
                    image.opacify(1.0)
                if self.active:
                    SDL_SetTextureColorMod(image.texture, 255, 255, 255)
            return
        left, bottom, right, top = _screen_rect(self.rect, camera)
        scale = camera.zoom if camera is not None else 1.0
        pulse = (math.sin(self.animation_time * 4.0) + 1.0) * .5
        SDL_SetRenderDrawBlendMode(pico2d_core.renderer, SDL_BLENDMODE_BLEND)
        if not self.active:
            draw_rectangle(left, top - 3 * scale, right, top,
                           139, 224, 244, 34, filled=True)
            for x in range(int(left + 10 * scale), int(right), max(1, int(28 * scale))):
                draw_rectangle(x, top - 3 * scale, x + 7 * scale, top,
                               174, 235, 255, 90, filled=True)
            SDL_SetRenderDrawBlendMode(pico2d_core.renderer, 0)
            return
        glow = int(46 + 32 * pulse)
        draw_rectangle(left - 5 * scale, bottom - 5 * scale,
                       right + 5 * scale, top + 9 * scale,
                       92, 213, 255, glow, filled=True)
        draw_rectangle(left, bottom, right, top,
                       35, 116, 158, 224, filled=True)
        draw_rectangle(left + 3 * scale, top - 8 * scale,
                       right - 3 * scale, top - 2 * scale,
                       168, 242, 255, 238, filled=True)
        draw_rectangle(left + 8 * scale, bottom + 4 * scale,
                       right - 8 * scale, top - 10 * scale,
                       69, 174, 207, 118, filled=True)
        for index in range(1, 5):
            x = left + (right - left) * index / 5
            draw_line(x, bottom + 7 * scale, x, top - 10 * scale,
                      159, 232, 255, 145)
        SDL_SetRenderDrawBlendMode(pico2d_core.renderer, 0)


class Crank:
    def __init__(self, object_id, rect, target_id, interaction_range=55):
        self.object_id = object_id
        self.rect = tuple(rect)
        self.target_id = target_id
        self.interaction_range = interaction_range
        self.active = False
        self.nearby = False
        self.angle = 0.0

    def rotate_for_displacement(self, dx):
        # Positive displacement turns clockwise in pico2d's coordinates.
        self.angle -= dx * (2 * math.pi / 180)

    def update(self, actors):
        left, bottom, right, top = self.rect
        def in_range(actor):
            al, ab, ar, at = actor.get_collision_box()
            dx = max(left - ar, al - right, 0)
            dy = max(bottom - at, ab - top, 0)
            return actor.grounded and dx * dx + dy * dy <= self.interaction_range ** 2
        self.nearby = any(in_range(actor) for actor in actors)
        self.active = any(in_range(actor) and actor.last_command.interact_held
                          for actor in actors)

    def draw(self, camera=None):
        left, bottom, right, top = self.rect
        width, height = right - left, top - bottom
        # Draw the pedestal and wheel from separate parts of the same sprite.
        # The wheel image includes the projecting handle, so its rotation
        # pivot is offset to the center of the circular wheel.
        image = self.image
        wheel_height = 580
        base_height = image.h - 550
        base_x = (left + right) / 2
        base_y = bottom + height * base_height / image.h / 2
        pivot_x = left + width * 305 / image.w
        pivot_y = bottom + height * (image.h - 296) / image.h
        offset_x = width * (image.w / 2 - 305) / image.w
        offset_y = height * (296 - wheel_height / 2) / image.h
        wheel_x = pivot_x + offset_x * math.cos(self.angle) - offset_y * math.sin(self.angle)
        wheel_y = pivot_y + offset_x * math.sin(self.angle) + offset_y * math.cos(self.angle)
        base_w, base_h = width, height * base_height / image.h
        wheel_w, wheel_h = width, height * wheel_height / image.h
        if camera is not None:
            base_x, base_y = camera.world_to_screen(base_x, base_y)
            wheel_x, wheel_y = camera.world_to_screen(wheel_x, wheel_y)
            base_w, base_h = camera.transform_size(base_w), camera.transform_size(base_h)
            wheel_w, wheel_h = camera.transform_size(wheel_w), camera.transform_size(wheel_h)
        image.clip_composite_draw(0, 0, image.w, base_height, 0, '',
                                  base_x, base_y, base_w, base_h)
        image.clip_composite_draw(0, image.h - wheel_height, image.w, wheel_height,
                                  self.angle, '', wheel_x, wheel_y, wheel_w, wheel_h)
        if self.nearby:
            width = height = 42
            x, y = (left + right) / 2, top + 26
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            crop = int(min(self.prompt.w, self.prompt.h) * .65)
            self.prompt.clip_draw((self.prompt.w - crop) // 2,
                                  (self.prompt.h - crop) // 2,
                                  crop, crop, x, y, width, height)


class MovingPlatform:
    def __init__(self, object_id, rect, end_x, speed, latch_on_signal=False,
                 signal_marks=0):
        self.object_id = object_id
        self.rect = tuple(float(v) for v in rect)
        self.start_x = self.rect[0]
        self.end_x = float(end_x)
        self.speed = float(speed)
        self.latch_on_signal = latch_on_signal
        self.signal_marks = signal_marks
        self.started = False
        if self.end_x < self.start_x or self.speed <= 0:
            raise ValueError('Moving platform requires a rightward endpoint and positive speed')

    def update(self, active, dt):
        if self.latch_on_signal:
            self.started = self.started or bool(active)
            active = self.started
        left, bottom, right, top = self.rect
        target = self.end_x if active else self.start_x
        distance = target - left
        dx = max(-self.speed * dt, min(self.speed * dt, distance))
        self.rect = (left + dx, bottom, right + dx, top)
        return dx

    def draw(self, camera=None):
        left, bottom, right, top = self.rect
        if self.signal_marks:
            half_width = (right - left) / 2
            track_y = (bottom + top) / 2
            track_left, y, track_right, _ = _screen_rect(
                (self.start_x + half_width, track_y, self.end_x + half_width, track_y),
                camera)
            for x in range(round(track_left), round(track_right), 14):
                draw_circle(x, y, 2, 181, 219, 218, 145, filled=True)
            draw_circle(track_right, y, 5, 181, 219, 218, 190)
        _draw_sprite(self.image, self.rect, camera, right - left, top - bottom)
        if self.signal_marks:
            sx, _, ex, ty = _screen_rect(self.rect, camera)
            _draw_signal_marks(sx, ty - 9, ex, 4, self.signal_marks)


class WindZone:
    def __init__(self, object_id, rect, normal_acceleration, active_acceleration):
        self.object_id = object_id
        self.rect = tuple(rect)
        self.normal_acceleration = normal_acceleration
        self.active_acceleration = active_acceleration
        self.active = False
        self.animation_time = 0.0

    def acceleration_at(self, x, y):
        left, bottom, right, top = self.rect
        if left <= x <= right and bottom <= y <= top:
            return self.active_acceleration if self.active else self.normal_acceleration
        return 0.0

    def draw(self, camera=None):
        left, bottom, right, top = self.rect
        direction = 1 if self.active else -1
        for index in range(5):
            phase = (self.animation_time * .35 + index * .23) % 1
            x = left + (phase if direction > 0 else 1 - phase) * (right - left)
            y = bottom + (index + 1) * (top - bottom) / 6
            width, height = 175, 48
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            self.image.opacify(.82)
            try:
                self.image.clip_composite_draw(0, 0, self.image.w, self.image.h, 0,
                    '' if direction > 0 else 'h', x, y, width, height)
            finally:
                self.image.opacify(1.0)


class EchoLever:
    """A lever toggled once by a nearby echo, remaining active until reset."""
    def __init__(self, object_id, rect, interaction_range=38):
        self.object_id = object_id
        self.rect = tuple(rect)
        self.interaction_range = interaction_range
        self.active = False
        self.nearby = False

    def update(self, actors):
        left, bottom, right, top = self.rect
        self.nearby = False
        for actor in actors:
            al, ab, ar, at = actor.get_collision_box()
            dx, dy = max(left - ar, al - right, 0), max(bottom - at, ab - top, 0)
            if (getattr(actor, 'is_echo', False) and actor.grounded
                    and dx * dx + dy * dy <= self.interaction_range ** 2):
                self.nearby = True
                if actor.last_command.interact_held:
                    self.active = True

    def draw(self, camera=None):
        left, bottom, right, top = self.rect
        w, h = right - left, top - bottom
        x, y = (left + right) / 2, (bottom + top) / 2
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            w, h = camera.transform_size(w), camera.transform_size(h)
        # Both frames have the same wall mount; only the handle changes position.
        self.image.clip_draw(1062 if self.active else 175, 170, 550, 570,
                             x, y, w, h)
        if self.nearby:
            x, y = (left + right) / 2, top + 24
            size = 42
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                size = camera.transform_size(size)
            crop = int(min(self.prompt.w, self.prompt.h) * .65)
            self.prompt.clip_draw((self.prompt.w - crop) // 2,
                                  (self.prompt.h - crop) // 2,
                                  crop, crop, x, y, size, size)


class Updraft:
    def __init__(self, rect, acceleration):
        self.rect, self.acceleration = tuple(rect), float(acceleration)
        self.animation_time = 0.0

    def acceleration_at(self, x, y):
        l, b, r, t = self.rect
        return self.acceleration if l <= x <= r and b <= y <= t else 0.0

    def draw(self, camera=None):
        l, b, r, t = self.rect
        x, y, w, h = (l + r) / 2, (b + t) / 2, r - l, t - b
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            w, h = camera.transform_size(w), camera.transform_size(h)
        self.image.opacify(.62 + .08 * math.sin(self.animation_time * 3))
        try:
            self.image.draw(x, y, w, h)
        finally:
            self.image.opacify(1.0)
