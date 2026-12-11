"""Stage inventory, echo holograms, and item placement."""
from copy import copy
import math
from game_audio import sound

from sdl2 import (
    SDL_BLENDMODE_ADD, SDL_BLENDMODE_BLEND, SDL_SetTextureAlphaMod,
    SDL_SetTextureBlendMode, SDL_SetTextureColorMod,
)


class StageItem:
    def __init__(self, item_id, rect, image, icon_clip=None, icon_angle=0.0):
        self.item_id = item_id
        self.rect = tuple(rect)
        self.image = image
        self.velocity_y = 0.0
        self.icon_clip = tuple(icon_clip) if icon_clip else None
        self.icon_angle = icon_angle
        self.hologram_color = None
        self.hologram_owner = None

    def draw_with_hologram(self, draw):
        if self.hologram_color is None:
            draw()
            return

        texture = self.image.texture
        try:
            SDL_SetTextureColorMod(texture, *self.hologram_color)
            SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_ADD)
            SDL_SetTextureAlphaMod(texture, 72)
            draw()
            SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_BLEND)
            SDL_SetTextureAlphaMod(texture, 155)
            draw()
        finally:
            SDL_SetTextureColorMod(texture, 255, 255, 255)
            SDL_SetTextureAlphaMod(texture, 255)
            SDL_SetTextureBlendMode(texture, SDL_BLENDMODE_BLEND)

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
        if glow is not None and self.hologram_color is None:
            try:
                SDL_SetTextureColorMod(glow.texture, 255, 217, 105)
                glow.opacify(.5 + .1 * math.sin(animation_time * 2.5))
                glow.draw(x, y, width * 1.75, height * 2.8)
            finally:
                glow.opacify(1.0)
                SDL_SetTextureColorMod(glow.texture, 255, 255, 255)
        self.draw_with_hologram(
            lambda: self._draw_sprite(x, y, width, height))
        if sparkle is not None and self.hologram_color is None:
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

    def _draw_sprite(self, x, y, width, height):
        if self.icon_clip:
            self.image.clip_draw(*self.icon_clip, x, y, width, height)
        else:
            self.image.draw(x, y, width, height)


class ItemSystem:
    def __init__(self, items=()):
        self.items = list(items)
        self.held = None
        self.owner = None
        self.allow_multiple_carriers = False
        self.other_carriers = []
        self.echo_held = []
        self.echo_holograms = []
        self.prompt = None
        self.nearby = None
        self.glow = None
        self.sparkle = None

    def held_for(self, actor):
        echo_item = self._get_actor_item(self.echo_held, actor)
        if echo_item is not None:
            return echo_item
        return self.held if self.owner is actor else self._get_actor_item(self.other_carriers, actor)

    def held_items(self):
        if self.held is not None and self.owner is not None:
            yield self.owner, self.held
        yield from self.echo_held
        yield from self.other_carriers

    def transfer_carried_item(self, source, destination):
        if self.owner is source:
            self.owner = destination
        for index, (owner, item) in enumerate(self.other_carriers):
            if owner is source:
                self.other_carriers[index] = (destination, item)

    def find_source_item(self, item_id):
        for _, item in self.held_items():
            if item.item_id == item_id and item.hologram_owner is None:
                return item
        return next((item for item in self.items
                     if item.item_id == item_id
                     and item.hologram_owner is None), None)

    def create_hologram_copy(self, actor, item, color):
        self.remove_echo_items(actor)
        hologram = copy(item)
        hologram.hologram_color = tuple(color)
        hologram.hologram_owner = actor
        self.echo_holograms.append((actor, hologram))
        self.echo_held.append((actor, hologram))
        return hologram

    def remove_echo_items(self, actor):
        self._pop_actor_item(self.echo_held, actor)
        hologram = self._pop_actor_item(self.echo_holograms, actor)
        if hologram is not None:
            self.items = [item for item in self.items if item is not hologram]

    @staticmethod
    def _get_actor_item(entries, actor):
        return next((item for owner, item in entries if owner is actor), None)

    @staticmethod
    def _set_actor_item(entries, actor, item):
        for index, (owner, _) in enumerate(entries):
            if owner is actor:
                entries[index] = (actor, item)
                return
        entries.append((actor, item))

    @staticmethod
    def _pop_actor_item(entries, actor):
        for index, (owner, item) in enumerate(entries):
            if owner is actor:
                del entries[index]
                return item
        return None

    def pickup(self, actor):
        if self.held_for(actor) is not None:
            return False
        left, bottom, right, top = actor.get_collision_box()
        candidates = []
        for item in self.items:
            if (item.hologram_owner is not None
                    and item.hologram_owner is not actor):
                continue
            il, ib, ir, it = item.rect
            dx, dy = max(il - right, left - ir, 0), max(ib - top, bottom - it, 0)
            if dx * dx + dy * dy <= 45 ** 2:
                candidates.append((dx * dx + dy * dy, item))
        if not candidates:
            return False
        item = min(candidates, key=lambda entry: entry[0])[1]
        self.items.remove(item)
        if item.hologram_owner is actor:
            self._set_actor_item(self.echo_held, actor, item)
        elif self.held is None:
            self.held = item
            self.owner = actor
        elif self.allow_multiple_carriers:
            self.other_carriers.append((actor, item))
        else:
            self.items.append(item)
            return False
        return True

    def drop(self, actor):
        other = self._pop_actor_item(self.other_carriers, actor)
        if other is not None:
            self._place_item(other, actor)
            self.items.append(other)
            return True
        hologram = self._pop_actor_item(self.echo_held, actor)
        if hologram is not None:
            self._place_item(hologram, actor)
            self.items.append(hologram)
            return True
        if self.held is None or self.owner is not actor:
            return False

        self._place_item(self.held, actor)
        self.items.append(self.held)
        self.held = None
        self.owner = None
        return True

    @staticmethod
    def _place_item(item, actor):
        left, bottom, right, top = item.rect
        width, height = right - left, top - bottom
        item.rect = (actor.x - width / 2, actor.y,
                     actor.x + width / 2, actor.y + height)
        item.velocity_y = 0.0

    def use(self, actor, stage):
        handler = getattr(self.held_for(actor), 'use', None)
        return bool(handler(actor, stage)) if callable(handler) else False

    def snapshot(self):
        stage_items = (item for item in self.items
                       if item.hologram_owner is None)
        state = (tuple((item, item.rect, item.velocity_y) for item in stage_items),
                 (self.held, self.held.rect, self.owner, self.held.velocity_y) if self.held is not None else None)
        if self.allow_multiple_carriers:
            return (*state, tuple((actor, item, item.rect, item.velocity_y) for actor, item in self.other_carriers))
        return state

    def restore(self, state):
        items, held, *extra = state
        self.other_carriers = []
        for actor, item, rect, speed in extra[0] if extra else ():
            item.rect, item.velocity_y = rect, speed
            self.other_carriers.append((actor, item))
        holograms = [item for item in self.items
                     if item.hologram_owner is not None]
        self.items = []
        for item, rect, velocity_y in items:
            item.rect = rect
            item.velocity_y = velocity_y
            self.items.append(item)
        self.items.extend(item for item in holograms if item not in self.items)
        self.held = held[0] if held is not None else None
        self.owner = held[2] if held is not None else None
        if held is not None:
            self.held.rect = held[1]
            self.held.velocity_y = held[3]

    def update(self, actors, stage, dt, *, skip_pickup=()):
        self.nearby = None
        factory = getattr(stage, 'factory', None)
        for item in self.items:
            if factory and item in factory.installed_cells.values():
                continue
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
            show_hint = not factory or not getattr(actor, 'is_echo', False) or actor.recording
            if show_hint and self.held_for(actor) is None:
                al, ab, ar, at = actor.get_collision_box()
                for item in self.items:
                    if (item.hologram_owner is not None
                            and item.hologram_owner is not actor):
                        continue
                    left, bottom, right, top = item.rect
                    dx, dy = max(left - ar, al - right, 0), max(bottom - at, ab - top, 0)
                    if dx * dx + dy * dy <= 45 ** 2:
                        self.nearby = item
                        break
            held = command.interact_held
            if held and not command.item_drop_pressed and actor not in skip_pickup:
                if self.pickup(actor) and dt:
                    sound.play('pickup', actor.x)
            actor._item_interact_was_held = held
            if command.item_drop_pressed and self.drop(actor) and dt:
                sound.play('drop', actor.x)
            if command.item_use_pressed:
                if factory and getattr(self.held_for(actor), 'item_id', None) == 'cell':
                    factory.insert_cell(actor, self)
                else:
                    self.use(actor, stage)

    def draw(self, camera=None, animation_time=0.0):
        for item in self.items:
            item.draw(camera, animation_time, self.glow, self.sparkle)
        if self.nearby in self.items and self.prompt is not None:
            left, _, right, top = self.nearby.rect
            x, y, size = (left + right) / 2, top + 42, 42
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                size = camera.transform_size(size)
            # The original artwork has a wide transparent margin.
            self.prompt.clip_draw(501, 243, 534, 541, x, y, size, size)
        for actor, item in self.held_items():
            self._draw_held_item(item, actor, camera)

    @staticmethod
    def _draw_held_item(item, owner, camera):
        image = item.image
        scale = getattr(owner, 'magic_scale', 1.0)
        x, y = owner.x, owner.y + 82 * scale
        width = 40 * scale
        if scale < 1:
            # Carry the prism at hand height inside the miniature gallery.
            x += (-1 if owner.facing_left else 1) * 22 * scale
            y = owner.y + 37 * scale
        clip = item.icon_clip
        height = width * (clip[3] / clip[2] if clip else image.h / image.w)
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            width, height = camera.transform_size(width), camera.transform_size(height)
        item.draw_with_hologram(
            lambda: item._draw_sprite(x, y, width, height))


class WateringCan(StageItem):
    def use(self, actor, stage):
        plants = getattr(stage, 'water_plants', None)
        return plants.activate_at(actor) if plants is not None else False


class KeyDoor:
    def __init__(self, rect, key_id, image):
        self.rect, self.key_id, self.image = tuple(rect), key_id, image
        self.is_open = False
        self.opening = False
        self.open_progress = 0.0

    def update(self, items, dt=1 / 60):
        if self.is_open:
            return
        if not self.opening:
            left, bottom, right, top = self.rect
            for owner, item in items.held_items():
                if item.item_id != self.key_id:
                    continue
                al, ab, ar, at = owner.get_collision_box()
                if ar >= left - 3 and al <= right + 3 and at > bottom and ab < top:
                    self.opening = True
                    break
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
