from pathlib import Path
import json

from pico2d import draw_circle, draw_line, draw_rectangle
from pico2d import pico2d as pico2d_core
from sdl2 import SDL_BLENDMODE_BLEND, SDL_SetRenderDrawBlendMode

from asset_cache import load_image
from game_audio import sound
from astral_sanctum import AstralSanctum
from factory import Factory
from cannon_system import CannonSystem
from game_objects import Crank, Door, EchoLever, EchoPlatform, MovingPlatform, PressurePlate, RunePortals, StageExit, Updraft, WindZone
from item_system import ItemSystem, StageItem, KeyDoor, WateringCan
from light_plant import LightPlant
from water_plants import WaterPlants


class StageMap:
    """A screen-sized illustrated stage with pixel-precise collision geometry."""

    def __init__(self, stage_path):
        self.path = Path(stage_path).resolve()
        with self.path.open(encoding='utf-8') as file:
            data = json.load(file)
        background = data.get('background')
        if background is None:
            registry = self.path.parent / 'backgrounds.json'
            if registry.is_file():
                with registry.open(encoding='utf-8') as file:
                    background = json.load(file).get(self.path.stem)
            if background is None:
                raise ValueError(f'No background configured for {self.path.name}')
        self.background_path = (self.path.parent / background).resolve()
        self.pixel_width, self.pixel_height = data['size']
        self.camera_zoom = data.get('camera_zoom', 1.0)
        self.player_spawn = tuple(data['player_spawn'])
        self.character_scale = data.get('character_scale', 1.0)
        self.collision_rects = [tuple(rect) for rect in data.get('collision_rects', [])]
        self.factory = Factory(data['factory'], self.pixel_width) if 'factory' in data else None
        if self.factory:
            self.collision_rects.extend(self.factory.ground)
            self.collision_rects.extend(rect for _, rect in self.factory.pillars)
        self.platform_rects = []
        self.slope_tiles = [tuple(slope) for slope in data.get('slopes', [])]
        self.doors = {}
        self.echo_platforms = {}
        self.moving_platforms = {}
        self.cranks = []
        self.wind_zones = {}
        self.pressure_plates = []
        self.echo_devices = []
        self.actor_specific_platforms = True
        self.one_way_platforms = []
        self.cloud_platforms = []
        self.clouds_are_combined = data.get('clouds_are_combined', False)
        self.cloud_sprite_clip = data.get('cloud_sprite_clip', [27, 126, 2119, 487])
        self.cloud_visuals = []
        self.lever_steps = []
        self.levers = []
        self.updrafts = []
        self.stage_exits = []
        self.echo_notice_seconds = 0.0
        self.animation_time = 0.0
        self.images = []
        self.portals = None
        if data.get('portal_pairs') or data.get('sanctum'):
            sprites = Path(__file__).resolve().parent / 'sprite'
            self.portals = RunePortals(
                data.get('portal_pairs', ()), load_image(str(sprites / 'world_04' / 'rune_portal.png')),
                load_image(str(sprites / 'interact_prompt_circle.png')),
            )
        self.item_system = ItemSystem(
            (WateringCan if item.get('type') == 'watering_can' else StageItem)(item['id'], item['rect'],
                      load_image(str((self.path.parent / item['sprite']).resolve())),
                      item.get('icon_clip'), item.get('icon_angle', 0.0))
            for item in data.get('items', [])
        )
        self.sanctum = AstralSanctum(data['sanctum'], self, load_image) if 'sanctum' in data else None
        if self.item_system.items:
            self.item_system.prompt = load_image(str(Path(__file__).resolve().parent / 'sprite' / 'interact_prompt_circle.png'))
            self.item_system.glow = load_image(str(Path(__file__).resolve().parent / 'sprite' / 'echo_slot_particle.png'))
            self.item_system.sparkle = load_image(str(Path(__file__).resolve().parent / 'sprite' / 'world02_goal_particle.png'))
        self.key_doors = [KeyDoor(item['rect'], item['key_id'],
                                  load_image(str((self.path.parent / item['sprite']).resolve())))
                          for item in data.get('key_doors', [])]
        light_config = data.get('light_plant')
        self.light_plant = None
        if light_config:
            sprite_paths = [light_config[name] for name in ('lamp_sprite', 'crown_sprite', 'vine_sprite', 'beam_sprite')]
            images = [load_image(str((self.path.parent / path).resolve())) for path in sprite_paths]
            images.append(load_image(str(Path(__file__).resolve().parent / 'sprite' / 'interact_prompt_circle.png')))
            images.append(load_image(str(Path(__file__).resolve().parent / 'sprite' / 'stage22_controls.png')))
            self.light_plant = LightPlant(light_config, images)
        water_config = data.get('water_plants')
        self.water_plants = None
        if water_config:
            images = [load_image(str((self.path.parent / water_config[key]).resolve()))
                      for key in ('crown_sprite', 'vine_sprite', 'sparkle_sprite')]
            images.append(load_image(str(Path(__file__).resolve().parent / 'sprite' / 'stage23_key_f.png')))
            self.water_plants = WaterPlants(water_config, *images)
        self.glass_walls = []
        for wall in data.get('glass_walls', []):
            self.glass_walls.append((tuple(wall['rect']),
                load_image(str((self.path.parent / wall['sprite']).resolve())),
                tuple(wall['clip']) if wall.get('clip') else None))
        self.lasers = []
        for laser in data.get('lasers', []):
            self.lasers.append((tuple(laser['rect']), tuple(laser.get('visual_rect', laser['rect'])),
                                load_image(str((self.path.parent / laser['sprite']).resolve())),
                                tuple(laser['clip']) if laser.get('clip') else None))
        for item in data.get('cloud_visuals', []):
            self.cloud_visuals.append((tuple(item['rect']), tuple(item['clip']),
                                       load_image(str((self.path.parent / item['sprite']).resolve()))))
        self.cannon = (CannonSystem(self, data['cannon'], load_image, self.path.parent)
                       if data.get('cannon') else None)
        for key, target in (('one_way_platforms', self.one_way_platforms),
                            ('cloud_platforms', self.cloud_platforms),
                            ('lever_steps', self.lever_steps)):
            for item in data.get(key, []):
                image = load_image(str((self.path.parent / item['sprite']).resolve()))
                target.append((tuple(item['rect']), image))
        for item in data.get('updrafts', []):
            draft = Updraft(item['rect'], item['acceleration'])
            draft.image = load_image(str((self.path.parent / item['sprite']).resolve()))
            self.updrafts.append(draft)
        for item in data.get('images', []):
            image = load_image(str((self.path.parent / item['path']).resolve()))
            self.images.append((image, tuple(item['rect']), item.get('source')))
        ids = set()
        for item in data.get('winds', []):
            object_id = item['id']
            if object_id in ids:
                raise ValueError(f'Duplicate stage object id: {object_id}')
            ids.add(object_id)
            wind = WindZone(object_id, item['rect'], item['normal_acceleration'],
                            item['active_acceleration'])
            wind.image = load_image(str((self.path.parent / item['sprite']).resolve()))
            self.wind_zones[object_id] = wind
        for item in data.get('platforms', []):
            object_id = item['id']
            if object_id in ids:
                raise ValueError(f'Duplicate stage object id: {object_id}')
            ids.add(object_id)
            if item.get('type') == 'EchoPlatform':
                self.echo_platforms[object_id] = EchoPlatform(
                    object_id, item['rect'])
                if item.get('sprite'):
                    self.echo_platforms[object_id].image = load_image(
                        str((self.path.parent / item['sprite']).resolve()))
                    if item.get('inactive_sprite'):
                        self.echo_platforms[object_id].inactive_image = load_image(
                            str((self.path.parent / item['inactive_sprite']).resolve()))
            elif item.get('type') == 'MovingPlatform':
                platform = MovingPlatform(object_id, item['rect'], item['end_x'], item['speed'],
                                          item.get('latch_on_signal', False),
                                          item.get('signal_marks', 0))
                platform.image = load_image(str((self.path.parent / item['sprite']).resolve()))
                self.moving_platforms[object_id] = platform
                self.platform_rects.append(platform.rect)
            else:
                raise ValueError(f"Unknown platform type: {item.get('type')}")
        for item in data.get('objects', []):
            if item['type'] == 'EchoDevice':
                continue
            object_id = item['id']
            if object_id in ids:
                raise ValueError(f'Duplicate stage object id: {object_id}')
            ids.add(object_id)
            rect = tuple(item['rect'])
            kind = item['type']
            if kind == 'Door':
                self.doors[object_id] = Door(
                    object_id, rect, item.get('required_plates', 1),
                    item.get('latch', False), item.get('signal_marks', 0),
                    item.get('hold_if_occupied', True))
            elif kind == 'PressurePlate':
                plate = PressurePlate(
                    object_id, item['target_id'], rect,
                    style=item.get('style', 'standard'),
                    requires_echo=item.get('requires_echo', False),
                    extra_target_ids=item.get('extra_target_ids', ()))
                plate.tint = tuple(item['tint']) if item.get('tint') else None
                if plate.requires_echo and item.get('echo_badge'):
                    plate.echo_badge = load_image(str(Path(__file__).resolve().parent /
                                                      'sprite' / 'echo_recording_crystal.png'))
                if item.get('sprites'):
                    idle, pressed = item['sprites']
                    plate.images = tuple(
                        load_image(str((self.path.parent / path).resolve()))
                        for path in (idle, pressed))
                self.pressure_plates.append(plate)
            elif kind == 'StageExit':
                self.stage_exits.append(StageExit(
                    object_id, rect, item.get('style', 'arch')))
                self.stage_exits[-1].emphasized = self.path.parent.name in ('world_01', 'world_02')
            elif kind == 'Crank':
                crank = Crank(object_id, rect, item['target_id'], item.get('interaction_range', 55))
                crank.image = load_image(str((self.path.parent / item['sprite']).resolve()))
                crank.prompt = load_image(str(Path(__file__).resolve().parent / 'sprite' / 'interact_prompt_circle.png'))
                self.cranks.append(crank)
            elif kind == 'EchoLever':
                lever = EchoLever(object_id, rect, item.get('interaction_range', 38))
                lever.image = load_image(str((self.path.parent / item['sprite']).resolve()))
                lever.prompt = load_image(str(Path(__file__).resolve().parent / 'sprite' / 'interact_prompt_circle.png'))
                self.levers.append(lever)
            else:
                raise ValueError(f'Unknown stage object type: {kind}')
            if kind == 'StageExit' and item.get('sprite'):
                image = load_image(str((self.path.parent / item['sprite']).resolve()))
                self.stage_exits[-1].stage_image = image
            if kind == 'StageExit' and item.get('glow_sprite'):
                self.stage_exits[-1].glow_image = load_image(
                    str((self.path.parent / item['glow_sprite']).resolve()))
        for plate in self.pressure_plates:
            for target_id in plate.target_ids:
                if target_id in self.doors:
                    plate.signal_marks = self.doors[target_id].signal_marks
                elif target_id in self.moving_platforms and self.moving_platforms[target_id].signal_marks:
                    plate.signal_marks = self.moving_platforms[target_id].signal_marks
                elif target_id not in self.echo_platforms and target_id not in self.moving_platforms:
                    raise ValueError(f'Unknown pressure plate target: {target_id}')
        for crank in self.cranks:
            if crank.target_id not in self.moving_platforms and crank.target_id not in self.wind_zones:
                raise ValueError(f'Unknown crank target: {crank.target_id}')
        self.echo_unlocked = True
        self.interact_prompt = None
        if data.get('objects') and not self.factory:
            sprite_dir = Path(__file__).resolve().parent / 'sprite'
            names = ('plate_idle', 'plate_pressed', 'door_closed',
                     'door_open', 'stage_exit')
            assets = {name: load_image(str(sprite_dir / f'{name}.png'))
                      for name in names}
            for door in self.doors.values():
                door.images = (assets['door_closed'], assets['door_open'])
            for plate in self.pressure_plates:
                if plate.images is None:
                    plate.images = (assets['plate_idle'], assets['plate_pressed'])
            for stage_exit in self.stage_exits:
                stage_exit.image = assets['stage_exit']

    def update(self, dt):
        self.animation_time += dt
        if self.cannon is not None:
            self.cannon.update(dt)
        self.echo_notice_seconds = max(0.0, self.echo_notice_seconds - dt)
        for stage_exit in self.stage_exits:
            stage_exit.update(dt)
        for wind in self.wind_zones.values():
            wind.animation_time += max(0, dt)
        for draft in self.updrafts:
            draft.animation_time += max(0, dt)

    def wind_acceleration_at(self, x, y):
        return sum(wind.acceleration_at(x, y) for wind in self.wind_zones.values())

    def updraft_acceleration_at(self, x, y):
        return sum(draft.acceleration_at(x, y) for draft in self.updrafts)

    def update_mechanisms(self, actors, dt=1 / 60):
        actors = tuple(actors)
        sanctum = getattr(self, 'sanctum', None)
        if sanctum:
            sanctum.travel(actors, dt)
        travelers = ()
        if getattr(self, 'portals', None):
            travelers = self.portals.update(actors, dt, sanctum.portal_pairs() if sanctum else (), self.item_system)
        if getattr(self, 'light_plant', None) is not None:
            self.light_plant.update(actors, dt)
        if getattr(self, 'item_system', None) is not None:
            self.item_system.update(actors, self, dt, skip_pickup=travelers)
            if sanctum:
                sanctum.update(actors, dt)
            if getattr(self, 'factory', None):
                self.factory.update(actors, self.item_system, dt)
            for door in self.key_doors:
                door.update(self.item_system, dt)
        if getattr(self, 'water_plants', None) is not None:
            self.water_plants.holder = next(
                (actor for actor in actors
                 if not getattr(actor, 'frozen', False)
                 and isinstance(self.item_system.held_for(actor), WateringCan)),
                None,
            )
            self.water_plants.update(actors, dt)
        if self.cannon is not None:
            self.cannon.clear_missing_occupant(actors)
        for crank in self.cranks:
            crank.update(actors)
        for object_id, wind in self.wind_zones.items():
            wind.active = any(c.active and c.target_id == object_id for c in self.cranks)
            for crank in self.cranks:
                if crank.target_id == object_id and crank.active:
                    crank.rotate_for_displacement(85 * dt)
        for plate in self.pressure_plates:
            plate.update(actors)
        for lever in self.levers:
            lever.update(actors)
        for object_id, platform in self.echo_platforms.items():
            activated = any(plate.is_pressed and object_id in plate.target_ids
                            for plate in self.pressure_plates)
            platform.update(activated, dt)
        for object_id, platform in self.moving_platforms.items():
            left, _, right, top = platform.rect
            riders = [actor for actor in actors if actor.grounded and not getattr(actor, 'frozen', False)
                      and abs(actor.get_collision_box()[1] - top) <= 1
                      and actor.get_collision_box()[2] > left
                      and actor.get_collision_box()[0] < right]
            active = (any(crank.active and crank.target_id == object_id for crank in self.cranks)
                      or any(plate.is_pressed and object_id in plate.target_ids
                             for plate in self.pressure_plates))
            dx = platform.update(active, dt)
            for crank in self.cranks:
                if crank.target_id == object_id:
                    crank.rotate_for_displacement(dx)
            self.platform_rects = [p.rect for p in self.echo_platforms.values() if p.active] + [
                p.rect for p in self.moving_platforms.values()]
            for actor in riders:
                actor.x, actor.y, actor.grounded, _ = self.move_actor(
                    actor.x, actor.y, actor.COLLIDER_WIDTH, actor.COLLIDER_HEIGHT, dx, 0)
        self.platform_rects = [
            platform.rect for platform in self.echo_platforms.values()
            if platform.active
        ] + [platform.rect for platform in self.moving_platforms.values()]
        if self.levers and all(lever.active for lever in self.levers):
            self.platform_rects.extend(rect for rect, _ in self.lever_steps)
        for object_id, door in self.doors.items():
            pressed = sum(plate.is_pressed and object_id in plate.target_ids
                          for plate in self.pressure_plates)
            door.update(pressed, actors)
        sound.observe(self, baseline=dt == 0)

    def touches_lethal_laser(self, actor):
        if actor is None or getattr(actor, 'is_echo', False):
            return False
        left, bottom, right, top = actor.get_collision_box()
        return any(right > l and left < r and top > b and bottom < t
                   for (l, b, r, t), _, _, _ in self.lasers)

    def capture_state(self):
        return {
            'sanctum': self.sanctum.snapshot() if getattr(self, 'sanctum', None) else None,
            'factory': self.factory.snapshot() if getattr(self, 'factory', None) else None,
            'water_plants': self.water_plants.snapshot() if getattr(self, 'water_plants', None) else None,
            'light_plant': self.light_plant.snapshot() if getattr(self, 'light_plant', None) else None,
            'items': self.item_system.snapshot() if hasattr(self, 'item_system') else None,
            'key_doors': [(door.is_open, door.opening, door.open_progress)
                          for door in getattr(self, 'key_doors', [])],
            'animation_time': self.animation_time,
            'echo_notice_seconds': self.echo_notice_seconds,
            'doors': {
                object_id: (door.is_open, door.pressed_count)
                for object_id, door in self.doors.items()
            },
            'pressure_plates': {
                plate.object_id: plate.is_pressed
                for plate in self.pressure_plates
            },
            'echo_platforms': {
                object_id: (platform.active, platform.animation_time)
                for object_id, platform in self.echo_platforms.items()
            },
            'moving_platforms': {
                object_id: platform.rect
                for object_id, platform in self.moving_platforms.items()
            },
            'moving_platform_started': {
                object_id: platform.started for object_id, platform in self.moving_platforms.items()
            },
            'wind_zones': {
                object_id: (wind.active, wind.animation_time) for object_id, wind in self.wind_zones.items()
            },
            'levers': {lever.object_id: lever.active for lever in getattr(self, 'levers', [])},
            'updrafts': [draft.animation_time for draft in getattr(self, 'updrafts', [])],
            'cannon': self.cannon.snapshot() if getattr(self, 'cannon', None) else None,
            'cranks': {
                crank.object_id: (crank.active, crank.nearby, crank.angle)
                for crank in self.cranks
            },
            'stage_exits': {
                stage_exit.object_id: stage_exit.animation_time
                for stage_exit in self.stage_exits
            },
            'echo_devices': {
                device.object_id: device.collected
                for device in self.echo_devices
            },
        }

    def restore_state(self, state):
        if state.get('sanctum') is not None:
            self.sanctum.restore(state['sanctum'])
        if state.get('factory') is not None:
            self.factory.restore(state['factory'])
        if getattr(self, 'water_plants', None) is not None and state.get('water_plants') is not None:
            self.water_plants.restore(state['water_plants'])
        if getattr(self, 'light_plant', None) is not None and state.get('light_plant') is not None:
            self.light_plant.restore(state['light_plant'])
        if getattr(self, 'item_system', None) is not None and state.get('items') is not None:
            self.item_system.restore(state['items'])
        for door, values in zip(getattr(self, 'key_doors', []), state.get('key_doors', [])):
            if isinstance(values, (tuple, list)):
                door.is_open, door.opening, door.open_progress = values
            else:
                door.is_open, door.opening, door.open_progress = values, False, float(values)
        self.animation_time = state['animation_time']
        self.echo_notice_seconds = state['echo_notice_seconds']
        for object_id, values in state['doors'].items():
            door = self.doors[object_id]
            door.is_open, door.pressed_count = values
        for plate in self.pressure_plates:
            plate.is_pressed = state['pressure_plates'][plate.object_id]
        for object_id, values in state['echo_platforms'].items():
            platform = self.echo_platforms[object_id]
            platform.active, platform.animation_time = values
        for object_id, rect in state['moving_platforms'].items():
            self.moving_platforms[object_id].rect = rect
        for object_id, started in state.get('moving_platform_started', {}).items():
            self.moving_platforms[object_id].started = started
        for object_id, values in state.get('wind_zones', {}).items():
            self.wind_zones[object_id].active, self.wind_zones[object_id].animation_time = values
        for draft, animation_time in zip(getattr(self, 'updrafts', []), state.get('updrafts', [])):
            draft.animation_time = animation_time
        if getattr(self, 'cannon', None) and state.get('cannon') is not None:
            self.cannon.restore(state['cannon'])
        for lever in getattr(self, 'levers', []):
            lever.active = state.get('levers', {}).get(lever.object_id, False)
        for crank in self.cranks:
            crank.active, crank.nearby, crank.angle = state['cranks'][crank.object_id]
        for stage_exit in self.stage_exits:
            stage_exit.animation_time = state['stage_exits'][stage_exit.object_id]
        for device in self.echo_devices:
            device.collected = state['echo_devices'][device.object_id]
        self.platform_rects = [
            platform.rect for platform in self.echo_platforms.values()
            if platform.active
        ] + [platform.rect for platform in self.moving_platforms.values()]
        if getattr(self, 'levers', []) and all(lever.active for lever in self.levers):
            self.platform_rects.extend(rect for rect, _ in self.lever_steps)

        sound.observe(self, baseline=True)

    def draw(self, camera=None):
        if self.factory:
            self.factory.draw(camera)
            self.item_system.draw(camera, self.animation_time)
            return
        for door in self.key_doors:
            door.draw(camera)
        for wind in self.wind_zones.values():
            wind.draw(camera)
        for draft in self.updrafts:
            draft.draw(camera)
        for image, (left, bottom, right, top), source in self.images:
            x, y = (left + right) / 2, (bottom + top) / 2
            width, height = right - left, top - bottom
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            if source is None:
                image.draw(x, y, width, height)
            else:
                image.clip_draw(*source, x, y, width, height)
        if self.light_plant is not None:
            self.light_plant.draw(camera)
        if self.portals:
            self.portals.draw(camera, self.sanctum.portal_pairs() if self.sanctum else ())
        if self.sanctum:
            self.sanctum.draw(camera)
        if self.water_plants is not None:
            self.water_plants.draw(camera)
        for (left, bottom, right, top), image, clip in self.glass_walls:
            x, y, width, height = (left + right) / 2, (bottom + top) / 2, right - left, top - bottom
            if camera:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            if clip:
                image.clip_draw(*clip, x, y, width, height)
            else:
                image.draw(x, y, width, height)
        for (beam_left, beam_bottom, beam_right, beam_top), (left, bottom, right, top), image, clip in self.lasers:
            if camera:
                beam_left, beam_bottom = camera.world_to_screen(beam_left, beam_bottom)
                beam_right, beam_top = camera.world_to_screen(beam_right, beam_top)
            center = (beam_bottom + beam_top) / 2
            thickness = beam_top - beam_bottom
            SDL_SetRenderDrawBlendMode(pico2d_core.renderer, SDL_BLENDMODE_BLEND)
            draw_rectangle(beam_left, center - thickness * 2, beam_right, center + thickness * 2,
                           255, 38, 25, 38, filled=True)
            draw_rectangle(beam_left, center - thickness / 2, beam_right, center + thickness / 2,
                           255, 35, 25, 210, filled=True)
            draw_rectangle(beam_left, center - thickness / 6, beam_right, center + thickness / 6,
                           255, 225, 190, 245, filled=True)
            x, y = (left + right) / 2, (bottom + top) / 2
            width, height = right - left, top - bottom
            if camera:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            if clip:
                image.clip_draw(*clip, x, y, width, height)
            else:
                image.draw(x, y, width, height)
        if self.cannon is not None:
            self.cannon.draw(camera)
        if not self.images:
            for rect in self.collision_rects:
                self._draw_ruin_geometry(rect, camera)
        for obj in (*self.doors.values(), *self.pressure_plates, *self.cranks,
                    *self.echo_devices, *self.stage_exits, *self.levers):
            obj.draw(camera)
        if self.sanctum:
            self.sanctum.draw_exit(camera, self.stage_exits[0].rect)
        for rect, image in self.one_way_platforms:
            left, bottom, right, top = rect
            x, y, width, height = (left + right) / 2, (bottom + top) / 2, right - left, top - bottom
            if self.path.parent.name == 'world_02':
                # Keep the walking surface at the collision top while showing
                # the platform's full illustrated depth underneath it.
                height = max(height, width * image.h / image.w)
                y = top + height * .20 - height / 2
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            image.draw(x, y, width, height)
        for (left, bottom, right, top), image in (() if self.clouds_are_combined else self.cloud_platforms):
            if self.path.parent.name == 'world_02':
                # This crop removes the cloud's transparent border. Its top
                # is the collision surface, with aspect ratio preserved.
                source = (15, 132, 2141, 421)
                width = right - left
                height = width * source[3] / source[2]
                x, y = (left + right) / 2, top - height / 2
            else:
                source = self.cloud_sprite_clip
                x, y, width, height = (left + right) / 2, top - 27, right - left, 54
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            image.clip_draw(*source, x, y, width, height)
        for (left, bottom, right, top), source, image in self.cloud_visuals:
            x, y, width, height = (left+right)/2, (bottom+top)/2, right-left, top-bottom
            if camera is not None:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
            image.clip_draw(*source, x, y, width, height)
        if self.levers and all(lever.active for lever in self.levers):
            for (left, bottom, right, top), image in self.lever_steps:
                x, y, width, height = (left + right) / 2, (bottom + top) / 2, right-left, top-bottom
                if camera is not None:
                    x, y = camera.world_to_screen(x, y)
                    width, height = camera.transform_size(width), camera.transform_size(height)
                image.draw(x, y, width, height)
        for platform in self.echo_platforms.values():
            platform.draw(camera)
        for platform in self.moving_platforms.values():
            platform.draw(camera)
        self.item_system.draw(camera, self.animation_time)

    def _draw_ruin_geometry(self, rect, camera):
        left, bottom, right, top = rect
        if camera is not None:
            left, bottom = camera.world_to_screen(left, bottom)
            right, top = camera.world_to_screen(right, top)
            scale = camera.zoom
        else:
            scale = 1.0
        width, height = right - left, top - bottom
        if width <= 0 or height <= 0:
            return

        is_wall = height > width * .68
        draw_rectangle(left, bottom, right, top, 44, 57, 91, filled=True)
        if is_wall:
            block_h, block_w = 42 * scale, 64 * scale
            row, y = 0, bottom + 4 * scale
            while y < top - 18 * scale:
                offset = 0 if row % 2 == 0 else block_w / 2
                draw_line(left, y, right, y, 71, 84, 119, 170)
                x = left + offset
                while x < right:
                    if x > left + 2:
                        draw_line(x, y, x, min(top, y + block_h),
                                  67, 79, 110, 145)
                    x += block_w
                y += block_h
                row += 1
            draw_rectangle(left, bottom, right, bottom + 12 * scale,
                           27, 37, 67, filled=True)
            draw_rectangle(left, top - 11 * scale, right, top,
                           165, 178, 202, filled=True)
            draw_line(left + 5 * scale, top - 13 * scale,
                      right - 3 * scale, top - 13 * scale,
                      222, 211, 207, 210)
            for x, y in ((left + width * .20, bottom + height * .30),
                         (left + width * .72, bottom + height * .68)):
                draw_circle(x, y, max(1, int(round(3.5 * scale))),
                            81, 207, 192, 150, filled=True)
                draw_line(x, y - 12 * scale, x, y - 4 * scale,
                          86, 193, 184, 160)
            return

        top_h = min(22 * scale, height * .20)
        draw_rectangle(left, bottom, right, bottom + height * .40,
                       35, 46, 76, filled=True)
        draw_rectangle(left + 3 * scale, bottom + height * .40,
                       right - 2 * scale, top - top_h,
                       62, 78, 116, filled=True)
        draw_rectangle(left, top - top_h, right, top,
                       183, 184, 199, filled=True)
        draw_rectangle(left + 3 * scale, top - 5 * scale,
                       right - 3 * scale, top - 2 * scale,
                       225, 215, 201, filled=True)
        draw_line(left + 4 * scale, top - top_h - 1 * scale,
                  right - 3 * scale, top - top_h - 1 * scale,
                  104, 123, 155, 220)
        tile_w = 48 * scale
        x, index = left + tile_w, 0
        while x < right - 3 * scale:
            seam_y = top - top_h + (3 if index % 2 else 7) * scale
            draw_line(x, bottom + height * .40, x, seam_y,
                      42, 57, 88, 145)
            draw_line(x + 3 * scale, seam_y, x + tile_w * .60, seam_y,
                      220, 205, 193, 150)
            x += tile_w
            index += 1
        for x in (left + width * .22, left + width * .78):
            draw_circle(x, bottom + height * .24,
                        max(1, int(round(3 * scale))),
                        60, 175, 184, 190, filled=True)

    @property
    def solid_rects(self):
        cannon = getattr(self, 'cannon', None)
        extras = ([cannon.button] + ([] if cannon.broken else [cannon.wall])) if cannon else []
        if getattr(self, 'factory', None):
            extras.extend(self.factory.bridges)
            extras.extend(self.factory.barriers)
        plant = getattr(self, 'light_plant', None)
        waters = getattr(self, 'water_plants', None)
        return self.collision_rects + self.platform_rects + extras + ([plant.platform] if plant else []) + (waters.platforms if waters else []) + [
            door.rect for door in self.doors.values() if not door.is_open
        ] + [door.rect for door in getattr(self, 'key_doors', []) if not door.is_open]

    def _slope_surface_at(self, x):
        surfaces = []
        for left, bottom, right, top, slope_type in self.slope_tiles:
            if left <= x <= right:
                ratio = (x - left) / (right - left)
                surface = (
                    bottom + ratio * (top - bottom)
                    if slope_type == 'SlopeUpRight'
                    else top - ratio * (top - bottom)
                )
                surfaces.append(surface)
        return max(surfaces) if surfaces else None

    def _slope_connects_to_platform(self, next_x, direction, rect):
        if rect not in self.platform_rects:
            return False

        left, _, right, top = rect
        for slope_left, _, slope_right, slope_top, slope_type in self.slope_tiles:
            if abs(top - slope_top) > 1:
                continue
            if direction > 0 and slope_type == 'SlopeUpRight' \
                    and abs(slope_right - left) <= 1 \
                    and slope_left <= next_x <= slope_right:
                return True
            if direction < 0 and slope_type == 'SlopeUpLeft' \
                    and abs(slope_left - right) <= 1 \
                    and slope_left <= next_x <= slope_right:
                return True
        return False

    def _slope_transition_surface(self, previous_x, x, direction):
        for slope_left, _, slope_right, slope_top, slope_type in self.slope_tiles:
            if direction > 0 and slope_type == 'SlopeUpRight' \
                    and previous_x <= slope_right <= x:
                touches_platform = any(
                    abs(left - slope_right) <= 1
                    and abs(top - slope_top) <= 1
                    for left, _, _, top in self.platform_rects
                )
                if touches_platform:
                    return slope_top
            if direction < 0 and slope_type == 'SlopeUpLeft' \
                    and x <= slope_left <= previous_x:
                touches_platform = any(
                    abs(right - slope_left) <= 1
                    and abs(top - slope_top) <= 1
                    for _, _, right, top in self.platform_rects
                )
                if touches_platform:
                    return slope_top
        return None

    def is_supported(self, x, y, width, tolerance=1.0, *, is_echo=False):
        left = x - width / 2
        right = x + width / 2
        surfaces = self.solid_rects + [rect for rect, _ in getattr(self, 'one_way_platforms', [])]
        if not is_echo:
            surfaces += [rect for rect, _, _ in getattr(self, 'glass_walls', [])]
        if is_echo:
            surfaces += [rect for rect, _ in getattr(self, 'cloud_platforms', [])]
        for rect_left, rect_bottom, rect_right, rect_top in surfaces:
            if abs(y - rect_top) <= tolerance and \
                    right > rect_left and left < rect_right:
                return True
        slope_surface = self._slope_surface_at(x)
        return slope_surface is not None and abs(y - slope_surface) <= tolerance

    def can_record_echo(self, actor):
        if getattr(self, 'factory', None) and actor.x > self.factory.data.get('record_until', self.pixel_width):
            return False
        # The body can enter clouds, but a newly created echo must not spawn inside one.
        if getattr(self, 'cannon', None) and self.cannon.occupant is actor:
            return False
        left, bottom, right, top = actor.get_collision_box()
        return not any(right > cl and left < cr and top > cb and bottom < ct
                       for (cl, cb, cr, ct), _ in self.cloud_platforms)

    def move_actor(self, x, y, width, height, dx, dy, *, is_echo=False):
        half_width = width / 2
        solid_rects = self.solid_rects + (
            [rect for rect, _ in getattr(self, 'cloud_platforms', [])] if is_echo else []
        )
        if not is_echo:
            solid_rects += [rect for rect, _, _ in getattr(self, 'glass_walls', [])]
        was_supported = self.is_supported(x, y, width, is_echo=is_echo)

        if dx:
            previous_x = x
            next_x = x + dx
            for left, bottom, right, top in solid_rects:
                if y < top and y + height > bottom:
                    if dx > 0 and x + half_width <= left and \
                            next_x + half_width > left:
                        if not (was_supported and self._slope_connects_to_platform(
                                next_x,
                                1,
                                (left, bottom, right, top),
                        )):
                            next_x = min(next_x, left - half_width)
                    elif dx < 0 and x - half_width >= right and \
                            next_x - half_width < right:
                        if not (was_supported and self._slope_connects_to_platform(
                                next_x,
                                -1,
                                (left, bottom, right, top),
                        )):
                            next_x = max(next_x, right + half_width)
            max_x = self.pixel_width - half_width
            x = self.pixel_width / 2 if max_x < half_width else \
                min(max(next_x, half_width), max_x)
            if was_supported:
                slope_surface = self._slope_surface_at(x)
                if slope_surface is not None and \
                        abs(slope_surface - y) <= abs(dx) + 1:
                    y = slope_surface
                elif slope_surface is None:
                    transition_surface = self._slope_transition_surface(
                        previous_x,
                        x,
                        1 if dx > 0 else -1,
                    )
                    if transition_surface is not None and \
                            abs(transition_surface - y) <= abs(dx) + 1:
                        y = transition_surface

        landed = False
        hit_ceiling = False
        if dy:
            next_y = y + dy
            for left, bottom, right, top in solid_rects:
                if x + half_width > left and x - half_width < right:
                    if dy < 0 and y >= top and next_y < top:
                        next_y = max(next_y, top)
                        landed = True
                    elif dy > 0 and y + height <= bottom and \
                            next_y + height > bottom:
                        next_y = min(next_y, bottom - height)
                        hit_ceiling = True
            if dy < 0:
                one_way = [rect for rect, _ in getattr(self, 'one_way_platforms', [])]
                for left, _, right, top in one_way:
                    if (x + half_width > left and x - half_width < right
                            and y >= top and next_y <= top):
                        next_y = max(next_y, top)
                        landed = True
            slope_surface = self._slope_surface_at(x)
            if slope_surface is not None:
                if dy < 0 and y >= slope_surface and \
                        next_y <= slope_surface:
                    next_y = max(next_y, slope_surface)
                    landed = True
                elif dy > 0 and y + height <= slope_surface and \
                        next_y + height > slope_surface:
                    next_y = min(next_y, slope_surface - height)
                    hit_ceiling = True
            y = next_y

        max_x = self.pixel_width - half_width
        x = self.pixel_width / 2 if max_x < half_width else \
            min(max(x, half_width), max_x)
        grounded = landed or (dy <= 0 and self.is_supported(x, y, width, is_echo=is_echo))
        return x, y, grounded, hit_ceiling
