import os
import math

from pico2d import *
from sdl2 import SDL_SetTextureColorMod

from asset_cache import load_image
from game_commands import ActorPose, PlayerCommand
from game_audio import sound


class MainCharacter:
    DRAW_SIZE = 96.0
    PIXELS_PER_METER = DRAW_SIZE / 1.2
    RUN_SPEED_KMPH = 10.0
    RUN_SPEED_MPS = RUN_SPEED_KMPH * 1000.0 / 3600.0
    MOVE_SPEED = RUN_SPEED_MPS * PIXELS_PER_METER
    JUMP_SPEED = 900.0
    GRAVITY = 1500.0
    MAX_DELTA_TIME = 0.1

    FRAME_WIDTH = 254
    FRAME_HEIGHT = 254
    FRAME_COUNT = 8
    RUN_FIRST_FRAME = 1
    STRIDE_LENGTH_M = 0.8
    RUN_FRAMES_PER_STRIDE = FRAME_COUNT - RUN_FIRST_FRAME
    RUN_FRAMES_PER_SECOND = (
        RUN_SPEED_MPS / STRIDE_LENGTH_M * RUN_FRAMES_PER_STRIDE
    )
    RUN_FRAME_DURATION = 1.0 / RUN_FRAMES_PER_SECOND
    IDLE_FRAME_COUNT = 6
    FRAMES_PER_SECOND = 8.0
    FRAME_DURATION = 1.0 / FRAMES_PER_SECOND
    AIR_FRAME_COUNT = 10
    JUMP_FRAME_COUNT = 4
    JUMP_FIRST_FRAME = 1
    FALL_FRAME_COUNT = 3
    LAND_FRAME_COUNT = 3
    FRAME_FOOT_OFFSET = 24
    LAND_DURATION = LAND_FRAME_COUNT * FRAME_DURATION

    COLLIDER_WIDTH = 36.0
    COLLIDER_HEIGHT = 60.0

    def __init__(
        self,
        x=400.0,
        y=50.0,
        ground_y=50.0,
        collision_map=None,
        sprite_images=None,
    ):
        if sprite_images is None:
            sprite_dir = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                'sprite',
            )
            sprite_images = (
                load_image(os.path.join(sprite_dir, 'mc_run.png')),
                load_image(os.path.join(sprite_dir, 'mc_idle.png')),
                load_image(os.path.join(sprite_dir, 'mc_jump_fall_land.png')),
            )

        self.run_image, self.idle_image, self.air_image = sprite_images
        self.sprite_images = sprite_images

        self.x = float(x)
        self.y = float(y)
        self.ground_y = float(ground_y)
        self.collision_map = collision_map
        self.base_draw_size = self.DRAW_SIZE * getattr(collision_map, 'character_scale', 1.0)
        self.DRAW_SIZE = self.base_draw_size
        self.magic_scale = 1.
        self.update_world_scale()
        self.velocity_y = 0.0
        self.wind_velocity_x = 0.0
        self.grounded = (
            collision_map.is_supported(
                self.x, self.y, self.COLLIDER_WIDTH,
                **({'is_echo': getattr(self, 'is_echo', False)}
                   if getattr(collision_map, 'actor_specific_platforms', False) else {}),
            )
            if collision_map is not None
            else self.y <= self.ground_y
        )
        if self.grounded and collision_map is None:
            self.y = self.ground_y

        self.facing_left = False
        self.pressed_keys = set()
        self.is_moving = False
        self.run_animation_time = 0.0
        self.state = 'IDLE' if self.grounded else 'FALL'
        self.animation_time = 0.0
        self._jump_pressed = False
        self._interact_pressed = False
        self._winch_pressed = False
        self._item_drop_pressed = False
        self._item_use_pressed = False
        self._item_interact_was_held = False
        self._pending_command = None
        self.last_command = PlayerCommand()
        self.frozen = False
        self.freeze_effect_time = 0.0

    def update_world_scale(self):
        sanctum = getattr(self.collision_map, 'sanctum', None)
        scale = sanctum.scale_at(self.x) if sanctum else 1.
        if self.magic_scale == scale:
            return
        self.magic_scale = scale
        self.DRAW_SIZE = self.base_draw_size * self.magic_scale
        self.COLLIDER_WIDTH = MainCharacter.COLLIDER_WIDTH * self.magic_scale
        self.COLLIDER_HEIGHT = MainCharacter.COLLIDER_HEIGHT * self.magic_scale
        self.JUMP_SPEED = MainCharacter.JUMP_SPEED * self.magic_scale ** .5

    def handle_event(self, event):
        if event.type == SDL_KEYDOWN:
            first_press = event.key not in self.pressed_keys
            self.pressed_keys.add(event.key)
            if first_press and event.key == SDLK_e:
                self._interact_pressed = True
            if first_press and event.key == SDLK_s:
                self._winch_pressed = True
            if first_press and event.key == SDLK_q:
                self._item_drop_pressed = True
            if first_press and event.key == SDLK_f:
                self._item_use_pressed = True
            cannon = getattr(self.collision_map, 'cannon', None)
            if event.key == SDLK_SPACE and getattr(self.collision_map, 'factory', None):
                self._jump_pressed |= first_press
            elif event.key == SDLK_SPACE and cannon is not None and cannon.occupant is self and not cannon.flying:
                self._jump_pressed = True
            elif event.key == SDLK_SPACE and self.grounded:
                self.grounded = False
                self.velocity_y = self.JUMP_SPEED
                sound.play('jump', self.x, soft=getattr(self, 'is_echo', False))
                self._set_state('JUMP')
                self._jump_pressed = True
            elif event.key == SDLK_SPACE and first_press:
                # The replay may have a floor where the recording had none.
                self._jump_pressed = True
        elif event.type == SDL_KEYUP:
            self.pressed_keys.discard(event.key)

    def command_for_tick(self):
        if self._pending_command is None:
            move_x = int(
                SDLK_RIGHT in self.pressed_keys or SDLK_d in self.pressed_keys
            ) - int(
                SDLK_LEFT in self.pressed_keys or SDLK_a in self.pressed_keys
            )
            self._pending_command = PlayerCommand(
                move_x=move_x,
                jump_pressed=self._jump_pressed,
                interact_held=SDLK_e in self.pressed_keys,
                interact_pressed=self._interact_pressed,
                winch_pressed=self._winch_pressed,
                item_drop_pressed=self._item_drop_pressed,
                item_use_pressed=self._item_use_pressed,
                aim_y=int(SDLK_w in self.pressed_keys) - int(SDLK_s in self.pressed_keys),
            )
            self._jump_pressed = False
            self._interact_pressed = False
            self._winch_pressed = False
            self._item_drop_pressed = False
            self._item_use_pressed = False
        return self._pending_command

    def capture_pose(self):
        factory = getattr(self.collision_map, 'factory', None)
        crane = factory.operated_by(self) if factory else None
        return ActorPose(
            self.x,
            self.y,
            self.facing_left,
            self.velocity_y,
            self.grounded,
            self.wind_velocity_x,
            crane.name if crane else None,
        )

    def capture_position(self):
        return self.x, self.y

    def restore_position(self, position):
        self.x, self.y = position

    def restore_pose(self, pose):
        self.x = pose.x
        self.y = pose.y
        self.update_world_scale()
        self.facing_left = pose.facing_left
        self.velocity_y = pose.velocity_y
        self.wind_velocity_x = pose.wind_velocity_x
        self.grounded = pose.grounded
        self.pressed_keys.clear()
        self.is_moving = False
        self._interact_pressed = False
        self._winch_pressed = False
        self._item_drop_pressed = False
        self._item_use_pressed = False
        self._item_interact_was_held = False
        self.run_animation_time = 0.0
        self.animation_time = 0.0
        self._jump_pressed = False
        self._pending_command = None
        self.last_command = PlayerCommand()
        self.state = (
            'IDLE' if self.grounded
            else 'JUMP' if self.velocity_y > 0
            else 'FALL'
        )

    def update(self, dt=1 / 60, command=None):
        if getattr(self.collision_map, 'sanctum', None):
            old_scale = self.magic_scale
            self.update_world_scale()
            if self.magic_scale != old_scale:
                sound.play('shrink', self.x, soft=getattr(self, 'is_echo', False))
        dt = max(0.0, min(float(dt), self.MAX_DELTA_TIME))
        if self.frozen:
            self.freeze_effect_time += dt
            return

        if command is None:
            command = self.command_for_tick()
        self._pending_command = None
        self.last_command = command
        cannon = getattr(self.collision_map, 'cannon', None)
        if cannon is not None and cannon.update_actor(self, command, dt):
            return
        move_x = command.move_x
        factory = getattr(self.collision_map, 'factory', None)
        if factory and factory.operated_by(self):
            self.is_moving = False
            self._set_state('IDLE')
            self.animation_time += dt
            return
        spot = getattr(self.collision_map, 'light_plant', None)
        if spot is not None and spot.controller is self:
            move_x = 0
        if command.jump_pressed and self.grounded:
            self.grounded = False
            self.velocity_y = self.JUMP_SPEED
            sound.play('jump', self.x, soft=getattr(self, 'is_echo', False))
            self._set_state('JUMP')

        self.is_moving = bool(move_x)
        if not self.is_moving:
            self.run_animation_time = 0.0

        updraft_at = getattr(self.collision_map, 'updraft_acceleration_at', None)
        updraft = updraft_at(self.x, self.y) if updraft_at else 0.0
        if self.grounded and updraft > self.GRAVITY:
            self.grounded = False
            sound.play('wind', self.x, soft=getattr(self, 'is_echo', False))
            self.velocity_y = max(self.velocity_y, 80.0)
        was_grounded = self.grounded
        if self.collision_map is None:
            self.x += move_x * self.MOVE_SPEED * dt
        if move_x:
            self.facing_left = move_x < 0

        movement_y = 0.0
        step_start_x = self.x
        if not self.grounded:
            self.velocity_y += (updraft - self.GRAVITY) * dt
            if updraft:
                self.velocity_y = min(self.velocity_y, 380.0)
            movement_y = self.velocity_y * dt
            wind_at = getattr(self.collision_map, 'wind_acceleration_at', None)
            wind_acceleration = wind_at(self.x, self.y) if wind_at else 0.0
            self.wind_velocity_x = max(-400, min(400,
                self.wind_velocity_x + wind_acceleration * dt))
            if not wind_acceleration:
                self.wind_velocity_x *= max(0.0, 1 - 2 * dt)
        else:
            self.wind_velocity_x = 0.0

        if self.collision_map is not None:
            previous_y = self.y
            self.x, self.y, self.grounded, hit_ceiling = \
                self.collision_map.move_actor(
                    self.x,
                    self.y,
                    self.COLLIDER_WIDTH,
                    self.COLLIDER_HEIGHT,
                    (move_x * self.MOVE_SPEED + self.wind_velocity_x) * dt,
                    movement_y,
                    **({'is_echo': getattr(self, 'is_echo', False)}
                       if getattr(self.collision_map, 'actor_specific_platforms', False) else {}),
                )
            if cannon is not None:
                cannon.hit_button(self, previous_y, hit_ceiling)
            if self.grounded or hit_ceiling:
                self.velocity_y = 0.0
            if self.grounded:
                self.wind_velocity_x = 0.0
        elif not self.grounded:
            self.y += movement_y
            if self.y <= self.ground_y:
                self.y = self.ground_y
                self.velocity_y = 0.0
                self.grounded = True

        if not self.grounded:
            self._set_state('JUMP' if self.velocity_y > 0 else 'FALL')
        elif not was_grounded:
            sound.play('land', self.x, soft=getattr(self, 'is_echo', False))
            self._set_state('RUN' if move_x else 'LAND')
        elif self.state == 'LAND':
            if move_x:
                self._set_state('RUN')
            elif self.animation_time >= self.LAND_DURATION:
                self._set_state('IDLE')
        else:
            self._set_state('RUN' if move_x else 'IDLE')

        self.animation_time += dt
        if self.state == 'RUN' and self.is_moving:
            step = int(self.run_animation_time * 4)
            self.run_animation_time += dt
            if int(self.run_animation_time * 4) != step and abs(self.x - step_start_x) > .1:
                sound.play('step', self.x, soft=getattr(self, 'is_echo', False))

    def draw(self, camera=None):
        cannon = getattr(self.collision_map, 'cannon', None)
        if cannon is not None and cannon.occupant is self and not cannon.flying:
            cannon.draw_occupant_head(self, camera)
            return
        if self.state == 'JUMP':
            frame_index = self.JUMP_FIRST_FRAME + min(
                int(self.animation_time / self.FRAME_DURATION),
                self.JUMP_FRAME_COUNT - self.JUMP_FIRST_FRAME - 1,
            )
            image = self.air_image
        elif self.state == 'FALL':
            frame_index = self.JUMP_FRAME_COUNT + (
                int(self.animation_time / self.FRAME_DURATION)
                % self.FALL_FRAME_COUNT
            )
            image = self.air_image
        elif self.state == 'LAND':
            frame_index = self.JUMP_FRAME_COUNT + self.FALL_FRAME_COUNT + min(
                int(self.animation_time / self.FRAME_DURATION),
                self.LAND_FRAME_COUNT - 1,
            )
            image = self.air_image
        elif self.state == 'IDLE':
            frame_index = (
                int(self.animation_time / self.FRAME_DURATION)
                % self.IDLE_FRAME_COUNT
            )
            image = self.idle_image
        else:
            frame_index = (
                self.RUN_FIRST_FRAME
                + int(self.run_animation_time / self.RUN_FRAME_DURATION)
                % (self.FRAME_COUNT - self.RUN_FIRST_FRAME)
                if self.is_moving
                else 0
            )
            image = self.run_image

        source_x = frame_index * self.FRAME_WIDTH
        factory = getattr(self.collision_map, 'factory', None)
        if factory:
            seat = next((c.console for c in factory.cranes if c.operator is self), None)
            if seat:
                # Seat back and desk conceal the lower body.
                crop_y = 83
                h = self.FRAME_HEIGHT-crop_y
                x, y = seat[0]-13, seat[1]+25+h*self.DRAW_SIZE/self.FRAME_HEIGHT/2
                scale = self.DRAW_SIZE/self.FRAME_WIDTH
                if camera:
                    x, y = camera.world_to_screen(x, y)
                    scale *= camera.zoom
                image.clip_composite_draw(source_x, crop_y, self.FRAME_WIDTH, h,
                                          0, '', x, y, self.FRAME_WIDTH*scale, h*scale)
                return
        draw_size = self.DRAW_SIZE
        draw_x = self.x
        draw_y = self.y + draw_size / 2 - (
            self.FRAME_FOOT_OFFSET * draw_size / self.FRAME_HEIGHT
        )
        if camera is not None:
            draw_x, draw_y = camera.world_to_screen(draw_x, draw_y)
            draw_size = camera.transform_size(draw_size)
        if self.frozen:
            pulse = (math.sin(self.freeze_effect_time * 3.0) + 1.0) / 2.0
            SDL_SetTextureColorMod(image.texture, int(165 + 25 * pulse),
                                   int(205 + 20 * pulse), 255)
        try:
            image.clip_composite_draw(
                source_x, 0, self.FRAME_WIDTH, self.FRAME_HEIGHT, 0,
                'h' if self.facing_left else '', draw_x, draw_y, draw_size, draw_size,
            )
        finally:
            if self.frozen:
                SDL_SetTextureColorMod(image.texture, 255, 255, 255)

    def get_collision_box(self):
        return (
            self.x - self.COLLIDER_WIDTH / 2,
            self.y,
            self.x + self.COLLIDER_WIDTH / 2,
            self.y + self.COLLIDER_HEIGHT,
        )

    def sprite_top(self):
        return self.y + self.DRAW_SIZE * (
            1 - self.FRAME_FOOT_OFFSET / self.FRAME_HEIGHT
        )

    def walk_out(self, dt):
        self.frozen = False
        self.facing_left = False
        self.is_moving = True
        self._set_state('RUN')
        self.x += self.MOVE_SPEED * dt
        self.animation_time += dt
        self.run_animation_time += dt

    def walk_in(self, dt, target_x):
        self.frozen = False
        self.facing_left = False
        self.is_moving = True
        self._set_state('RUN')
        self.x = min(self.x + self.MOVE_SPEED * dt, target_x)
        self.animation_time += dt
        self.run_animation_time += dt
        if self.x < target_x:
            return False

        self.is_moving = False
        self._set_state('IDLE' if self.grounded else 'FALL')
        return True

    def _set_state(self, state):
        if self.state != state:
            self.state = state
            self.animation_time = 0.0
            if state == 'RUN':
                self.run_animation_time = 0.0
