"""Background score, positional one-shots and audible puzzle transitions."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic

from pico2d import pico2d as pico
from sdl2.sdlmixer import (Mix_AllocateChannels, Mix_HaltChannel, Mix_HaltMusic,
                           Mix_PlayChannel, Mix_Playing, Mix_SetPanning, Mix_Volume)


class GameAudio:
    def __init__(self, settings_path=None):
        config_dir = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'Replay'
        self.settings_path = settings_path or config_dir / 'audio.json'
        self.volumes = {'music': 100, 'effects': 100}
        self.volume_changed = False
        self.channel_gains = {}
        self.music = {}
        self.effects = {}
        self.track = None
        self.gain = 0.0
        self.last_mix = 0.0
        self.last_effect = {}
        self.step_index = 0
        self.listener = 0
        self.view_width = 1280
        self.switches = {}

    def open(self):
        try:
            values = json.loads(self.settings_path.read_text(encoding='utf-8'))
            if isinstance(values, dict):
                for key in self.volumes:
                    if type(values.get(key)) is int:
                        self.volumes[key] = max(0, min(100, values[key]))
        except (OSError, ValueError):
            pass
        if not pico.audio_on:
            return
        root = Path(__file__).resolve().parent / 'audio'
        self.music = {p.stem: pico.load_music(str(p)) for p in (root/'music').glob('*.opus')}
        self.effects = {p.stem: pico.load_wav(str(p)) for p in (root/'sfx').glob('*.wav')}
        Mix_AllocateChannels(16)
        self.last_mix = monotonic()

    def set_volume(self, key, value):
        value = max(0, min(100, round(value)))
        if self.volumes[key] == value:
            return
        self.volumes[key] = value
        self.volume_changed = True
        if key == 'effects':
            for channel, gain in self.channel_gains.items():
                Mix_Volume(channel, round(gain * value / 100))
        elif self.track:
            self.music[self.track].set_volume(round(self.gain * value / 100))

    def save_volumes(self):
        if not self.volume_changed:
            return
        pending = None
        try:
            self.settings_path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile('w', dir=self.settings_path.parent, delete=False,
                                    encoding='utf-8') as file:
                pending = Path(file.name)
                json.dump(self.volumes, file)
            pending.replace(self.settings_path)
            self.volume_changed = False
        except OSError:
            if pending:
                pending.unlink(missing_ok=True)

    def close(self):
        self.save_volumes()
        if self.music or self.effects:
            Mix_HaltChannel(-1)
            Mix_HaltMusic()
        self.track = None
        self.gain = 0.
        self.music.clear()
        self.effects.clear()
        self.channel_gains.clear()
        self.last_effect.clear()
        self.switches.clear()

    def mix(self, screen, world, camera, recording=False):
        if not self.music:
            return
        self.listener, self.view_width = camera.x, camera.width / camera.zoom
        target = {'title': 'title', 'select': 'atlas'}.get(screen, f'world_{world}')
        now = monotonic()
        dt = min(.1, now-self.last_mix)
        self.last_mix = now
        if self.track != target:
            self.gain = max(0., self.gain - 320 * dt)
            if self.track:
                self.music[self.track].set_volume(round(self.gain * self.volumes['music'] / 100))
            if self.gain > 0:
                return
            self.track = target
            self.music[target].set_volume(0)
            self.music[target].repeat_play()
        volume = 24 if screen in ('pause', 'game_over') else 51 if recording else 65
        self.gain += max(-220*dt, min(volume-self.gain, 140*dt))
        self.music[target].set_volume(round(self.gain * self.volumes['music'] / 100))

    def play(self, name, x=None, *, soft=False):
        if not self.effects:
            return
        now = monotonic()
        # Identical switch clicks and four sets of footsteps can coincide in a single tick.
        key = (name, soft)
        if now - self.last_effect.get(key, -1.) < (.11 if name == 'step' else .065):
            return
        if name == 'step':
            self.step_index = (self.step_index + 1) % 3
            name = f'step_{self.step_index}'
        foreground = x is None
        channels = range(4) if foreground else range(4, 16)
        channel = next((c for c in channels if not Mix_Playing(c)), None)
        if channel is None:
            if not foreground:
                return
            channel = 0
        self.last_effect[key] = now
        offset = 0 if foreground else (x-self.listener) / max(1, self.view_width/2)
        pan = max(-.7, min(.7, offset*.55))
        volume = 64 if foreground else 60
        if name.startswith('step_'):
            volume = 22
        elif name in ('hover', 'plate_off', 'echo_end'):
            volume = 39
        gain = max(.25, 1/(1+.8*abs(offset))) * (.49 if soft else 1.)
        self.channel_gains[channel] = volume * gain
        Mix_Volume(channel, round(volume * gain * self.volumes['effects'] / 100))
        Mix_SetPanning(channel, round(255*(1-max(0,pan))), round(255*(1+min(0,pan))))
        Mix_PlayChannel(channel, self.effects[name].wav, 0)

    def menu_event(self, menu, event, screen):
        if not self.effects:
            return menu.handle_event(event)
        def selection():
            return (menu.mode, menu.world, menu.stage) if screen == 'select' else menu.selected
        before = selection()
        action = menu.handle_event(event)
        if action is not None:
            if action == 'continue':
                self.play('resume')
            elif action == 'restart':
                self.play('rewind')
            elif action in ('title', ('title',), 'quit', 'back'):
                self.play('back')
            else:
                self.play('confirm')
        elif before != selection():
            if screen == 'select' and before[0] != menu.mode:
                self.play('confirm' if menu.mode == 'stages' else 'back')
            else:
                self.play('hover')
        return action

    def observe(self, stage, *, baseline=False):
        if not self.effects:
            return
        if baseline:
            self.switches.clear()

        def changed(key, value, on, x, off=None):
            old = self.switches.get(key, value)
            self.switches[key] = value
            if old != value:
                cue = on if value else off
                if cue:
                    self.play(cue, x)

        for group, attr, on, off in (
                (stage.pressure_plates, 'is_pressed', 'plate_on', 'plate_off'),
                (stage.doors.values(), 'is_open', 'stone_door', 'stone_door'),
                (stage.key_doors, 'opening', 'stone_door', None),
                (stage.echo_platforms.values(), 'active', 'bridge', 'plate_off'),
                (stage.cranks, 'active', 'rail', None),
                (stage.levers, 'active', 'plate_on', None),
                (stage.wind_zones.values(), 'active', 'wind', 'wind')):
            for obj in group:
                changed(obj, getattr(obj, attr), on, (obj.rect[0]+obj.rect[2])/2, off)
        for platform in stage.moving_platforms.values():
            x = platform.rect[0]
            previous_x = self.switches.get(platform, x)
            self.switches[platform] = x
            changed(('motion', platform), abs(x-previous_x) > .01, 'rail', x, 'plate_off')
        plant = stage.light_plant
        if plant:
            changed('lamp', plant.beam_on, 'power', plant.lamp_x)
            changed('leaf', plant.illuminated, 'growth', plant.plant_x)
        f = stage.factory
        if f:
            for name, (x, _) in f.pads.items():
                changed(('pad', name), name in f.live, 'plate_on', x, 'plate_off')
            for name, (x, _) in f.sockets.items():
                changed(('socket', name), name in f.live, 'power', x, 'plate_off')
            for crane in f.cranes:
                changed(('seat', crane.name), crane.operator is not None, 'plate_on', crane.console[0], 'plate_off')
                moving = bool(crane.destination) and abs(crane.x-f.docks[crane.destination][0]) > 1
                changed(('rail', crane.name), moving, 'rail', crane.x, 'plate_off')
                changed(('hook', crane.name), crane.operation in ('pick', 'place'), 'winch', crane.x)
                changed(('load', crane.name), crane.load, 'cargo', crane.x, 'cargo')
            for i, pit in enumerate(f.pits):
                changed(('bridge', i), f.powered(pit['requires']), 'bridge', pit['left'], 'stone_door')
            changed('shutter', f.powered(f.exit_requires), 'stone_door', f.width-72, 'stone_door')
            if f.inspection:
                changed('inspection', any(p in f.live for p in f.inspection['release']),
                        'stone_door', f.inspection['x'], 'stone_door')
            if f.scanner:
                changed('scan', f.lock_time > 0, 'scan', f.scanner['x'])
        room = stage.sanctum
        if room:
            for name, seal in room.seals.items():
                changed(('seal', name), name in room.awake, 'seal', seal['at'][0])


sound = GameAudio()
