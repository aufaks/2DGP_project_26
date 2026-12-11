"""Temporary growing platforms activated by a watering can."""
from game_audio import sound


class WaterPlants:
    GROW_TIME = 2.0
    HOLD_TIME = 1.0
    SHRINK_TIME = 2.0

    def __init__(self, config, crown, vine, sparkle, prompt):
        self.crown, self.vine, self.sparkle, self.prompt = crown, vine, sparkle, prompt
        self.holder = None
        self.positions = config['positions']
        self.base_y = config['base_y']
        self.initial = config['initial_top']
        self.maximum = config['maximum_top']
        self.timers = [-1.0] * len(self.positions)
        self.tops = [float(self.initial)] * len(self.positions)
        self.crown_clip = tuple(config['crown_clip'])

    def activate_at(self, actor):
        if not actor.grounded:
            return False
        left, _, right, _ = actor.get_collision_box()
        for i, x in enumerate(self.positions):
            if right > x - 68 and left < x + 68 and abs(actor.y - self.tops[i]) <= 3:
                if self.timers[i] >= 0:
                    return False
                self.timers[i] = 0.0
                sound.play('water', actor.x)
                return True
        return False

    @property
    def platforms(self):
        return [(x - 68, y - 12, x + 68, y) for x, y in zip(self.positions, self.tops)]

    def snapshot(self):
        return (tuple(self.timers), tuple(self.tops))

    def restore(self, state):
        self.timers, self.tops = list(state[0]), list(state[1])

    def update(self, actors, dt):
        for i, timer in enumerate(self.timers):
            if timer < 0:
                continue
            old = self.tops[i]
            timer += max(0.0, dt)
            if timer < self.GROW_TIME:
                progress = timer / self.GROW_TIME
            elif timer < self.GROW_TIME + self.HOLD_TIME:
                progress = 1.0
            elif timer < self.GROW_TIME + self.HOLD_TIME + self.SHRINK_TIME:
                progress = 1.0 - (timer - self.GROW_TIME - self.HOLD_TIME) / self.SHRINK_TIME
            else:
                timer, progress = -1.0, 0.0
            progress = progress * progress * (3 - 2 * progress)
            self.timers[i] = timer
            self.tops[i] = self.initial + (self.maximum - self.initial) * progress
            delta = self.tops[i] - old
            for actor in actors:
                left, bottom, right, top = actor.get_collision_box()
                overlaps_horizontally = (
                    right > self.positions[i] - 68
                    and left < self.positions[i] + 68
                )
                if getattr(actor, 'frozen', False) or not overlaps_horizontally:
                    continue
                if actor.grounded and abs(actor.y - old) <= 2:
                    actor.y += delta
                elif (delta > 0 and not actor.grounded
                      and getattr(actor, 'velocity_y', 0) <= 0
                      and top > old and bottom < self.tops[i]):
                    actor.y = self.tops[i]
                    actor.grounded = True
                    actor.velocity_y = 0

    def draw(self, camera=None):
        for i, (x, top) in enumerate(zip(self.positions, self.tops)):
            segment = 220
            for y in range(int(self.base_y), int(top), segment):
                height = min(segment, top - y)
                if height <= 0:
                    continue
                sx, sy, w, h = x, y + height / 2, segment * 186 / 2172, height
                if camera:
                    sx, sy = camera.world_to_screen(sx, sy)
                    w, h = camera.transform_size(w), camera.transform_size(h)
                self.vine.clip_draw(265, 0, 186, max(1, int(2172 * height / segment)), sx, sy, w, h)
            _, _, cw, ch = self.crown_clip
            width, height = 136, 136 * ch / cw
            sx, sy = x, top - height / 2
            if camera:
                sx, sy = camera.world_to_screen(sx, sy)
                width, height = camera.transform_size(width), camera.transform_size(height)
            self.crown.clip_draw(*self.crown_clip, sx, sy, width, height)
            if self.timers[i] >= 0:
                crop = min(self.sparkle.w, self.sparkle.h) // 2
                size = camera.transform_size(28) if camera else 28
                for offset in (-.3, .2):
                    self.sparkle.clip_draw((self.sparkle.w - crop) // 2, (self.sparkle.h - crop) // 2,
                                           crop, crop, sx + width * offset, sy + height, size, size)
            elif (self.holder is not None and self.holder.grounded and
                  self.holder.get_collision_box()[2] > x - 68 and
                  self.holder.get_collision_box()[0] < x + 68 and
                  abs(self.holder.y - top) <= 3):
                px, py, size = x, top + 57, 34
                if camera:
                    px, py = camera.world_to_screen(px, py)
                    size = camera.transform_size(size)
                self.prompt.draw(px, py, size, size)
