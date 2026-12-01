"""Single-slot inventory and stage item placement."""
import math

from sdl2 import SDL_SetTextureColorMod


class StageItem:
    def __init__(self, item_id, rect, image, icon_clip=None, icon_angle=0.0):
        self.item_id = item_id
        self.rect = tuple(rect)
        self.image = image
        self.velocity_y = 0.0
        self.icon_clip = tuple(icon_clip) if icon_clip else None
        self.icon_angle = icon_angle

    def draw(self, camera=None, animation_time=0.0, glow=None, sparkle=None):
        left, bottom, right, top = self.rect
        x = (left + right) / 2
        width = (right - left) * 1.12
        if self.icon_clip:
            _, _, clip_width, clip_height = self.icon_clip
            height = width * clip_height / clip_width
        else:
            height = top - bottom
        y = bottom + height / 2 + 8 + 3 * math.sin(animation_time * 2.5)
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            width, height = camera.transform_size(width), camera.transform_size(height)
        if glow is not None:
            try:
                SDL_SetTextureColorMod(glow.texture, 255, 217, 105)
                glow.opacify(.5 + .1 * math.sin(animation_time * 2.5))
                glow.draw(x, y, width * 1.75, height * 2.8)
            finally:
                glow.opacify(1.0)
                SDL_SetTextureColorMod(glow.texture, 255, 255, 255)
        if self.icon_clip:
            self.image.clip_draw(*self.icon_clip, x, y, width, height)
        else:
            self.image.draw(x, y, width, height)
        if sparkle is not None:
            crop = min(sparkle.w, sparkle.h) // 2
            size = camera.transform_size(25) if camera is not None else 25
            try:
                for index, (dx, dy) in enumerate(((-.42, .18), (.34, .37), (.05, -.36))):
                    phase = animation_time * 2.3 + index * 2.1
                    sparkle.opacify(.65 + .3 * (math.sin(phase) + 1) / 2)
                    sparkle.clip_draw((sparkle.w - crop) // 2, (sparkle.h - crop) // 2,
                                      crop, crop, x + dx * width, y + dy * height,
                                      size, size)
            finally:
                sparkle.opacify(1.0)


class ItemSystem:
    def __init__(self, items=()):
        self.items = list(items)
        self.held = None
        self.owner = None
        self.prompt = None
        self.nearby = None
        self.glow = None
        self.sparkle = None

    def pickup(self, actor):
        if self.held is not None:
            return False
        left, bottom, right, top = actor.get_collision_box()
        candidates = []
        for item in self.items:
            il, ib, ir, it = item.rect
            dx, dy = max(il - right, left - ir, 0), max(ib - top, bottom - it, 0)
            if dx * dx + dy * dy <= 45 ** 2:
                candidates.append((dx * dx + dy * dy, item))
        if not candidates:
            return False
        self.held = min(candidates, key=lambda entry: entry[0])[1]
        self.items.remove(self.held)
        self.owner = actor
        return True

    def drop(self, actor):
        if self.held is None or self.owner is not actor:
            return False
        left, bottom, right, top = self.held.rect
        width, height = right - left, top - bottom
        self.held.rect = (actor.x - width / 2, actor.y,
                          actor.x + width / 2, actor.y + height)
        self.held.velocity_y = 0.0
        self.items.append(self.held)
        self.held = None
        self.owner = None
        return True

    def use(self, actor, stage):
        # Individual item types may implement use; passive items need no handler.
        handler = getattr(self.held, 'use', None) if self.owner is actor else None
        return bool(handler(actor, stage)) if callable(handler) else False

    def snapshot(self):
        return (tuple((item, item.rect, item.velocity_y) for item in self.items),
                (self.held, self.held.rect, self.owner, self.held.velocity_y) if self.held is not None else None)

    def restore(self, state):
        items, held = state
        self.items = []
        for item, rect, velocity_y in items:
            item.rect = rect
            item.velocity_y = velocity_y
            self.items.append(item)
        self.held = held[0] if held is not None else None
        self.owner = held[2] if held is not None else None
        if held is not None:
            self.held.rect = held[1]
            self.held.velocity_y = held[3]

    def update(self, actors, stage, dt):
        self.nearby = None
        for item in self.items:
            left, bottom, right, top = item.rect
            width, height = right - left, top - bottom
            item.velocity_y = max(item.velocity_y - 1500 * dt, -800)
            x, y, grounded, _ = stage.move_actor((left + right) / 2, bottom,
                                                   width, height, 0, item.velocity_y * dt)
            item.rect = (x - width / 2, y, x + width / 2, y + height)
            if grounded:
                item.velocity_y = 0
        for actor in actors:
            if getattr(actor, 'frozen', False):
                continue
            command = getattr(actor, 'last_command', None)
            if command is None:
                continue
            if self.held is None:
                al, ab, ar, at = actor.get_collision_box()
                for item in self.items:
                    left, bottom, right, top = item.rect
                    dx, dy = max(left - ar, al - right, 0), max(bottom - at, ab - top, 0)
                    if dx * dx + dy * dy <= 45 ** 2:
                        self.nearby = item
                        break
            held = command.interact_held
            if held and not getattr(actor, '_item_interact_was_held', False):
                self.pickup(actor)
            actor._item_interact_was_held = held
            if command.item_drop_pressed:
                self.drop(actor)
            if command.item_use_pressed:
                self.use(actor, stage)

    def draw(self, camera=None, animation_time=0.0):
        for item in self.items:
            item.draw(camera, animation_time, self.glow, self.sparkle)
        if self.nearby is not None and self.prompt is not None:
            left, _, right, top = self.nearby.rect
            x, y, size = (left + right) / 2, top + 42, 42
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                size = camera.transform_size(size)
            # The original artwork has a wide transparent margin.
            self.prompt.clip_draw(501, 243, 534, 541, x, y, size, size)
        if self.held is not None and self.owner is not None:
            image = self.held.image
            x, y = self.owner.x, self.owner.y + 82
            width = 40
            clip = self.held.icon_clip
            height = width * (clip[3] / clip[2] if clip else image.h / image.w)
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            if clip:
                image.clip_draw(*clip, x, y, width, height)
            else:
                image.draw(x, y, width, height)


class KeyDoor:
    def __init__(self, rect, key_id, image):
        self.rect, self.key_id, self.image = tuple(rect), key_id, image
        self.is_open = False
        self.opening = False
        self.open_progress = 0.0

    def update(self, items, dt=1 / 60):
        if self.is_open:
            return
        if not self.opening and items.held is not None and items.held.item_id == self.key_id and items.owner is not None:
            left, bottom, right, top = self.rect
            al, ab, ar, at = items.owner.get_collision_box()
            if ar >= left - 3 and al <= right + 3 and at > bottom and ab < top:
                self.opening = True
        if self.opening:
            self.open_progress = min(1.0, self.open_progress + max(dt, 0) / .45)
            if self.open_progress >= 1.0:
                self.is_open = True

    def draw(self, camera=None):
        if self.is_open:
            return
        left, bottom, right, top = self.rect
        top += 16  # The door enters behind the platform instead of stopping below it.
        full_height = top - bottom
        height = full_height * (1 - self.open_progress)
        x, y = (left + right) / 2, top - height / 2
        width = full_height * self.image.w / self.image.h
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            width, height = camera.transform_size(width), camera.transform_size(height)
        self.image.clip_draw(0, 0, self.image.w, max(1, int(self.image.h * (1 - self.open_progress))),
                             x, y, width, height)
