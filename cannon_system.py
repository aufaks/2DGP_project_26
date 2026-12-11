"""Stage 1-9 cannon, ceiling switch and breakable wall."""
import math
from game_audio import sound


class CannonSystem:
    FIRE_EFFECT_DURATION = 0.65

    def __init__(self, stage, data, load_image, root):
        self.stage = stage
        self.rect = tuple(data['rect'])
        self.button = tuple(data['button'])
        self.button_draw_top = data.get('button_draw_top', self.button[3])
        self.wall = tuple(data['wall'])
        # Zero points up; positive angles turn clockwise toward the right.
        self.angle = float(data.get('angle', 0))
        self.speed = float(data.get('speed', 1000))
        self.image = load_image(str((root / data['sprite']).resolve()))
        self.base_image = load_image(str((root / data['base_sprite']).resolve()))
        self.wall_image = load_image(str((root / data['wall_sprite']).resolve()))
        self.button_image = load_image(str((root / data['button_sprite']).resolve()))
        self.button_pressed_image = load_image(str((root / data['button_pressed_sprite']).resolve()))
        self.prompt = load_image(str((root / data['prompt_sprite']).resolve()))
        self.aim_keys = load_image(str((root / data['aim_keys_sprite']).resolve()))
        self.fire_image = load_image(str((root / data['fire_sprite']).resolve()))
        self.occupant = None
        self.flying = False
        self.broken = False
        self.button_time = 0.0
        self.fire_time = 0.0
        self.fire_angle = self.angle
        self.nearby = False

    def snapshot(self):
        return (self.angle, self.occupant, self.flying, self.broken, self.button_time,
                self.fire_time, self.fire_angle)

    def restore(self, state):
        (self.angle, self.occupant, self.flying, self.broken, self.button_time,
         self.fire_time, self.fire_angle) = state

    def clear_missing_occupant(self, actors):
        if self.occupant is not None and self.occupant not in actors:
            self.occupant = None
            self.flying = False
        left, bottom, right, _ = self.rect
        self.nearby = any(not getattr(actor, 'frozen', False) and actor.grounded
                          and left - 45 <= actor.x <= right + 45
                          and abs(actor.y - bottom) <= 12 for actor in actors)

    def update_actor(self, actor, command, dt):
        held = getattr(actor, '_cannon_interact_held', False)
        actor._cannon_interact_held = command.interact_held
        if self.occupant is actor:
            if self.flying:
                self._fly(actor, dt)
            elif command.jump_pressed:
                self.occupant = None
                actor.grounded = False
                actor.velocity_y = actor.JUMP_SPEED
                actor._set_state('JUMP')
            else:
                self.angle = max(-90.0, min(90.0, self.angle + command.move_x * 55 * dt))
                actor.x = (self.rect[0] + self.rect[2]) / 2
                actor.y = self.rect[1] + 18
                actor.grounded = False
                actor.velocity_y = 0
                actor.is_moving = False
                actor._set_state('IDLE')
            actor.animation_time += dt
            return True
        left, bottom, right, top = self.rect
        if (self.occupant is None and command.interact_held and not held
                and actor.grounded and left - 45 <= actor.x <= right + 45
                and abs(actor.y - bottom) <= 12):
            self.occupant = actor
            actor.x = (left + right) / 2
            actor.y = bottom + 18
            actor.grounded = False
            actor.velocity_y = 0
            actor.is_moving = False
            actor._set_state('IDLE')
            return True
        return False

    def hit_button(self, actor, previous_y, hit_ceiling):
        left, bottom, right, _ = self.button
        if (hit_ceiling and actor.x + actor.COLLIDER_WIDTH / 2 > left
                and actor.x - actor.COLLIDER_WIDTH / 2 < right
                and previous_y + actor.COLLIDER_HEIGHT <= bottom + 1
                and abs(actor.y + actor.COLLIDER_HEIGHT - bottom) <= 1):
            self.button_time = .25
            self.fire_time = self.FIRE_EFFECT_DURATION
            sound.play('launch', self.rect[0])
            self.fire_angle = self.angle
            if self.occupant is not None and not self.flying:
                self.flying = True

    def _fly(self, actor, dt):
        angle = math.radians(self.angle)
        dx, dy = self.speed * math.sin(angle) * dt, self.speed * math.cos(angle) * dt
        steps = max(1, math.ceil(max(abs(dx), abs(dy)) / 4))
        for _ in range(steps):
            nx, ny = actor.x + dx / steps, actor.y + dy / steps
            half = actor.COLLIDER_WIDTH / 2
            box = (nx - half, ny, nx + half, ny + actor.COLLIDER_HEIGHT)
            def overlaps(rect):
                return box[2] > rect[0] and box[0] < rect[2] and box[3] > rect[1] and box[1] < rect[3]
            if not self.broken and overlaps(self.wall):
                self.broken = True
                sound.play('break', self.wall[0])
                self._stop(actor)
                return
            obstacles = self.stage.collision_rects + self.stage.platform_rects
            obstacles += [door.rect for door in self.stage.doors.values() if not door.is_open]
            if getattr(actor, 'is_echo', False):
                obstacles += [r for r, _ in self.stage.cloud_platforms]
            if (box[0] < 0 or box[2] > self.stage.pixel_width or box[1] < 0
                    or box[3] > self.stage.pixel_height
                    or any(overlaps(rect) for rect in obstacles)):
                self._stop(actor)
                return
            actor.x, actor.y = nx, ny

    def _stop(self, actor):
        self.occupant = None
        self.flying = False
        actor.grounded = False
        actor.velocity_y = 90
        actor.wind_velocity_x = -85 if self.angle >= 0 else 85
        actor._set_state('FALL')

    def update(self, dt):
        self.button_time = max(0.0, self.button_time - dt)
        self.fire_time = max(0.0, self.fire_time - max(0.0, dt))

    def barrel_motion(self):
        """A quick squash followed by a damped spring back to the idle shape."""
        if self.fire_time <= 0:
            return 1.0, 1.0, 0.0
        elapsed = self.FIRE_EFFECT_DURATION - self.fire_time
        spring = math.exp(-10.0 * elapsed) * math.cos(23.0 * elapsed)
        return 1.0 + .20 * spring, 1.0 - .24 * spring, 5.0 * spring

    def draw_occupant_head(self, actor, camera=None):
        angle = math.radians(self.angle)
        center = (self.rect[0] + self.rect[2]) / 2
        x = center + 84 * math.sin(angle)
        y = self.rect[1] + 40 + 84 * math.cos(angle)
        scale = actor.DRAW_SIZE / actor.__class__.DRAW_SIZE
        w, h = 46 * scale, 34 * scale
        if camera is not None:
            x, y = camera.world_to_screen(x, y)
            w, h = camera.transform_size(w), camera.transform_size(h)
        actor.idle_image.clip_composite_draw(60, 132, 130, 96, -angle,
                                             'h' if actor.facing_left else '',
                                             x, y, w, h)

    def draw(self, camera=None):
        def draw(image, rect, angle=0, source=None):
            l, b, r, t = rect
            x, y, w, h = (l+r)/2, (b+t)/2, r-l, t-b
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                w, h = camera.transform_size(w), camera.transform_size(h)
            source = source or (0, 0, image.w, image.h)
            image.clip_composite_draw(*source, angle, '', x, y, w, h)
        if not self.broken:
            draw(self.wall_image, self.wall, source=(255, 30, 514, 1472))
        left, bottom, right, _ = self.button
        draw(self.button_pressed_image if self.button_time else self.button_image,
             (left, bottom, right, self.button_draw_top), math.pi)
        l, b, r, t = self.rect
        center = (l+r)/2
        draw(self.base_image, (center-57, b-2, center+57, b+58),
             source=(254, 146, 1028, 638))
        # Rotate the upright barrel around its lower pivot, not around its centre.
        angle = math.radians(self.angle)
        width_scale, height_scale, recoil = self.barrel_motion()
        half_w, half_h = 32 * width_scale, 43 * height_scale
        distance = half_h - recoil
        bx, by = center + distance*math.sin(angle), b+40 + distance*math.cos(angle)
        draw(self.image, (bx-half_w, by-half_h, bx+half_w, by+half_h),
             -angle, (317, 111, 621, 984))
        if self.fire_time > 0:
            progress = 1.0 - self.fire_time / self.FIRE_EFFECT_DURATION
            scale = .78 + .35 * min(1.0, progress * 4)
            width, height = 82 * scale, 98 * scale
            fire_angle = math.radians(self.fire_angle)
            distance = 86 * height_scale - recoil + height / 2 - 8
            fx = center + distance * math.sin(fire_angle)
            fy = b + 40 + distance * math.cos(fire_angle)
            opacity = .78 * min(1.0, self.fire_time / .30)
            self.fire_image.opacify(opacity)
            try:
                draw(self.fire_image, (fx-width/2, fy-height/2,
                                       fx+width/2, fy+height/2),
                     -fire_angle, (205, 65, 852, 1117))
            finally:
                self.fire_image.opacify(1.0)
        if self.occupant is None and self.nearby:
            l,b,r,t = self.rect
            draw(self.prompt, ((l+r)/2-20, t+6, (l+r)/2+20, t+46))
        elif self.occupant is not None and not self.flying:
            draw(self.aim_keys, (center-55, t+105, center-21, t+139),
                 source=(230, 42, 630, 654))
            draw(self.aim_keys, (center+21, t+105, center+55, t+139),
                 source=(1312, 42, 630, 654))
