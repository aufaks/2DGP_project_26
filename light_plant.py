"""A controllable spotlight and the plant that grows towards its beam."""
import math


class LightPlant:
    def __init__(self, config, images):
        self.lamp_x, self.lamp_y = config['lamp_position']
        self.plant_x, self.base_y = config['plant_position']
        self.leaf_y = float(config['initial_top'])
        self.max_y = float(config['max_top'])
        self.lamp, self.crown, self.vine, self.beam, self.prompt, self.controls = images
        self.angle = math.radians(-20)
        self.controller = None
        self.beam_on = False
        self.illuminated = False
        self._pressed = {}
        self.nearby = False

    @property
    def platform(self):
        return (self.plant_x - 72, self.leaf_y - 15,
                self.plant_x + 72, self.leaf_y)

    @property
    def beam_origin(self):
        return (self.lamp_x + 27 * math.cos(self.angle),
                self.lamp_y + 27 * math.sin(self.angle))

    def snapshot(self):
        return (self.leaf_y, self.angle, self.controller, self.beam_on,
                self.illuminated, dict(self._pressed))

    def restore(self, state):
        (self.leaf_y, self.angle, self.controller, self.beam_on,
         self.illuminated, pressed) = state
        self._pressed = dict(pressed)

    def update(self, actors, dt):
        self.nearby = any(not getattr(a, 'frozen', False) and
                          abs(a.x - self.lamp_x) < 65 and abs(a.y - self.lamp_y) < 85
                          for a in actors)
        if self.controller not in actors or getattr(self.controller, 'frozen', False):
            self.controller = None
        for actor in actors:
            if getattr(actor, 'frozen', False):
                continue
            command = actor.last_command
            pressed = command.interact_held
            previous = self._pressed.get(actor, False)
            self._pressed[actor] = pressed
            if pressed and not previous:
                if self.controller is actor:
                    self.controller = None
                elif self.controller is None and abs(actor.x - self.lamp_x) < 65 and abs(actor.y - self.lamp_y) < 85:
                    self.controller = actor
        self._pressed = {a: p for a, p in self._pressed.items() if a in actors}
        self.beam_on = self.controller is not None
        if self.controller is not None:
            self.angle = max(math.radians(-65), min(math.radians(65),
                self.angle + self.controller.last_command.aim_y * dt * 1.15))
        # Test the ray at the crown only; the stem never activates growth.
        origin_x, origin_y = self.beam_origin
        dx = self.plant_x - origin_x
        ray_y = origin_y + math.tan(self.angle) * dx
        self.illuminated = self.beam_on and abs(ray_y - (self.leaf_y - 8)) <= 30
        if self.illuminated and self.leaf_y < self.max_y:
            old_top = self.leaf_y
            self.leaf_y = min(self.max_y, self.leaf_y + 55 * dt)
            for actor in actors:
                if (not getattr(actor, 'frozen', False) and actor.grounded
                        and abs(actor.y - old_top) <= 2
                        and abs(actor.x - self.plant_x) < 84):
                    actor.y += self.leaf_y - old_top

    @staticmethod
    def _draw(image, x, y, w, h, camera):
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            w, h = camera.transform_size(w), camera.transform_size(h)
        image.draw(x, y, w, h)

    def draw(self, camera=None):
        # A repeating vine keeps its natural proportions throughout growth.
        segment_h = 220
        for y in range(int(self.base_y), int(self.leaf_y), segment_h):
            height = min(segment_h, self.leaf_y - y)
            if height <= 0:
                continue
            x, cy, w, h = self.plant_x, y + height / 2, segment_h * 186 / 2172, height
            if camera is not None:
                x, cy = camera.world_to_screen(x, cy)
                w, h = camera.transform_size(w), camera.transform_size(h)
            self.vine.clip_draw(265, 0, 186, max(1, int(2172 * height / segment_h)),
                                x, cy, w, h)
        crown_h = 144 * 519 / 1744
        x, y, w, h = self.plant_x, self.leaf_y - crown_h / 2, 144, crown_h
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            w, h = camera.transform_size(w), camera.transform_size(h)
        self.crown.clip_draw(17, 176, 1744, 519, x, y, w, h)
        # Draw the pedestal separately so the projector head can turn.
        scale = 82 / 1034
        x, y, w, h = self.lamp_x, self.lamp_y - 61 + 476 * scale / 2, 844 * scale, 476 * scale
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            w, h = camera.transform_size(w), camera.transform_size(h)
        self.lamp.clip_draw(264, 73, 844, 476, x, y, w, h)
        x, y, w, h = self.lamp_x, self.lamp_y, 844 * scale, 608 * scale
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            w, h = camera.transform_size(w), camera.transform_size(h)
        self.lamp.clip_composite_draw(264, 499, 844, 608, self.angle, '', x, y, w, h)
        if self.beam_on:
            length = 850
            origin_x, origin_y = self.beam_origin
            x = origin_x + math.cos(self.angle) * length / 2
            y = origin_y + math.sin(self.angle) * length / 2
            w, h = length, length * 445 / 2074
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                w, h = camera.transform_size(w), camera.transform_size(h)
            self.beam.opacify(.65)
            try:
                self.beam.clip_composite_draw(36, 131, 2074, 445,
                                              self.angle, '', x, y, w, h)
            finally:
                self.beam.opacify(1.0)
        if self.controller is None and self.nearby:
            size = camera.transform_size(38) if camera is not None else 38
            self.prompt.clip_draw(501, 243, 534, 541,
                                  *self._prompt_position(camera), size, size)
        elif self.controller is not None:
            self._draw(self.controls, self.lamp_x, self.lamp_y + 76, 125, 33, camera)

    def _prompt_position(self, camera):
        x, y = self.lamp_x, self.lamp_y + 64
        return camera.world_to_screen(x, y) if camera is not None else (x, y)
