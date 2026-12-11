"""World four's star seals, spatial seams and material-only relays."""
from pathlib import Path
from game_audio import sound
from math import pi, sin

from sdl2 import SDL_SetTextureColorMod


def near(x, y, point, reach=48):
    return abs(x - point[0]) <= reach and abs(y - point[1]) <= 8


def build_terrain(stage, terrain, load, root):
    """Use the same span for collision and the finished, proportionate stone tiles."""
    floor = 148
    def tile(name, left, bottom, width, crop, scale):
        image = load(str(root / (name + '.png')))
        stage.images.append((image, (left, bottom, left + width, bottom + crop[3] * scale), crop))

    for left, right in terrain['banks']:
        stage.collision_rects.append((left, 0, right, floor))
        start, end = left, right
        for at_left, name, sx, sy, sw, sh, lip in (
                (True, 'pit_edge_drop_left', 3, 4, 512, 247, 30),
                (False, 'pit_edge_drop_right', 3, 4, 521, 254, 37)):
            if (at_left and left == 0) or (not at_left and right == stage.pixel_width):
                continue
            scale = floor / (sh - lip)
            room = right - left
            if left and right < stage.pixel_width:
                room /= 2
            width = min(room, sw * scale)
            pixels = round(width / scale)
            crop = (sx if at_left else sx + sw - pixels, sy, pixels, sh)
            tile(name, left if at_left else right - width, 0, width, crop, scale)
            if at_left:
                start += width
            else:
                end -= width
        while end - start > .01:
            width = min(floor * 3, end - start)
            tile('floor_continuous', start, 0, width, (0, 0, round(width*724/floor), 724), floor/724)
            start += width
    for x, top, kind in terrain.get('pillars', ()):
        crop = (3, 3, 250, 518) if kind == 'tall' else (3, 3, 471, 260)
        scale = (top - floor) / crop[3]
        width = crop[2] * scale
        tile('pillar_' + kind, x-width/2, floor, width, crop, scale)
        stage.collision_rects.append((x-width/2, floor, x+width/2, top))


class AstralSanctum:
    def __init__(self, data, stage, load):
        self.stage = stage
        stage.item_system.allow_multiple_carriers = True
        self.seals = data.get('seals', {})
        self.altars = data['altars']
        self.wells = data.get('wells', [])
        self.seam = data.get('edge_seam')
        self.relays = data.get('relays', {})
        self.stars = data.get('stars', [])
        self.seal_gates = data.get('seal_gates', [])
        self.lens = data.get('miniature_gallery')
        self.homes = {item.item_id: item.rect for item in stage.item_system.items}
        self.lit = set()
        self.sent = set()
        self.awake = set()
        self.ringing = {}
        self.tracers = {}
        self.cast_pair = ()
        self.focus_hint = None
        self.drop_hint = None
        root = Path(__file__).resolve().parent / 'sprite'
        build_terrain(stage, data['terrain'], load, root / 'world_04')
        if self.lens:
            left, bottom, right, top = self.lens['canopy']
            stage.collision_rects.append((left, bottom, right, top))
            crown = load(str(root / 'world_04' / 'pillar_tall.png'))
            stage.images.append((crown, (left, bottom, right, top), (3, 3, 250, 518)))
        symbols = ('seal_sun', 'seal_moon', 'seal_star', 'seal_orbit')
        self.glyphs = dict(zip(self.seals, symbols))
        self.art = {key: load(str(root / 'world_04' / (key + '.png')))
                    for key in ('star_altar', 'sending_bowl', 'star_prism', 'rift_wand', 'spatial_rift',
                                'rune_portal', *symbols)}
        for key, name in [('pad', 'world01_inset_plate_idle'), ('down', 'world01_inset_plate_pressed'),
                          ('echo', 'echo_recording_crystal'), ('use', 'stage23_key_f'),
                          ('drop', 'world_04/drop_q')]:
            self.art[key] = load(str(root / (name + '.png')))

    @property
    def exit_open(self):
        return len(self.lit) == len(self.altars)

    def portal_pairs(self):
        pairs = [gate['pair'] for gate in self.seal_gates if gate['seal'] in self.awake]
        if self.cast_pair:
            pairs.append(self.cast_pair)
        return pairs

    def scale_at(self, x):
        if self.lens and self.lens['span'][0] <= x <= self.lens['span'][1]:
            return .54
        return 1.

    def snapshot(self):
        return (self.lit.copy(), self.sent.copy(), self.ringing.copy(), self.cast_pair,
                self.awake.copy(), {name: group.copy() for name, group in self.tracers.items()})

    def restore(self, state):
        lit, sent, ringing, self.cast_pair, awake, tracers = state
        self.lit, self.sent, self.ringing, self.awake = lit.copy(), sent.copy(), ringing.copy(), awake.copy()
        self.tracers = {name: group.copy() for name, group in tracers.items()}
        self.focus_hint = self.drop_hint = None

    def fall_destination(self, x, y):
        if y > -8:
            return None
        for well in self.wells:
            if well['span'][0] <= x <= well['span'][1]:
                if well.get('switch') in self.awake:
                    return well['alternate']
                return well['to']
        return None

    def target_star(self, actor):
        direction = -1 if actor.facing_left else 1
        possible = [star['at'] for star in self.stars
                    if 105 <= (star['at'][0] - actor.x) * direction <= 1450
                    and set(star.get('needs', ())) <= self.awake | self.lit]
        return min(possible, key=lambda p: abs(p[0] - actor.x), default=None)

    def travel(self, actors, dt):
        self.focus_hint = None
        width = self.stage.pixel_width
        for actor in actors:
            if actor.frozen:
                continue
            dest = self.fall_destination(actor.x, actor.y)
            if dest and dt:
                sound.play('portal', actor.x)
                actor.x, actor.y = dest
                actor.grounded = False
                actor.velocity_y = min(0, actor.velocity_y)
                continue
            command = actor.last_command
            if self.seam and dt and self.seam[0] <= actor.y < self.seam[1]:
                margin = actor.COLLIDER_WIDTH / 2
                if command.move_x < 0 and actor.x <= margin + .01:
                    sound.play('portal', actor.x)
                    actor.x = width - margin - 5
                elif command.move_x > 0 and actor.x >= width - margin - .01:
                    sound.play('portal', actor.x)
                    actor.x = margin + 5
            if not actor.grounded:
                continue
            held = self.stage.item_system.held_for(actor)
            if held and held.item_id == 'wand':
                star = self.target_star(actor)
                if star:
                    if not getattr(actor, 'is_echo', False) or actor.recording:
                        self.focus_hint = (actor.x, actor.y + 100)
                    if dt and command.item_use_pressed:
                        sound.play('cast', actor.x)
                        self.cast_pair = ((actor.x, actor.y), tuple(star))

    def update(self, actors, dt):
        self.drop_hint = None
        items = self.stage.item_system
        active = [actor for actor in actors if not actor.frozen]
        self.update_seals(active, dt)
        for item in items.items:
            l, b, r, t = item.rect
            x = (l + r) / 2
            dest = self.fall_destination(x, b)
            if not dest and item.item_id == 'prism':
                for name, relay in self.relays.items():
                    if near(x, b, relay['from']) and set(relay.get('needs', ())) <= self.awake:
                        dest = relay['to']
                        if dt:
                            self.sent.add(name)
                        break
            if dest and dt:
                sound.play('relay', x)
                dx, dy = dest[0] - x, dest[1] - b
                item.rect = l + dx, b + dy, r + dx, t + dy
                item.velocity_y = 0
            elif b < -160 and dt:
                item.rect = self.homes[item.item_id]
                item.velocity_y = 0

        for actor in active:
            item = items.held_for(actor)
            if item and item.item_id == 'prism' and (not getattr(actor, 'is_echo', False) or actor.recording):
                self.drop_hint = next((r['from'] for r in self.relays.values()
                                       if near(actor.x, actor.y, r['from'])), None)
        for name, altar in self.altars.items():
            if not dt or name in self.lit or not set(altar['needs']) <= self.awake | self.lit:
                continue
            if not set(altar.get('received', ())) <= self.sent:
                continue
            for actor in active:
                if not actor.grounded or not near(actor.x, actor.y, altar['at']):
                    continue
                if altar.get('bearer') == 'echo' and not getattr(actor, 'is_echo', False):
                    continue
                if altar.get('bearer') and getattr(items.held_for(actor), 'item_id', None) != 'prism':
                    continue
                self.lit.add(name)
                sound.play('altar', actor.x)
                break

    def update_seals(self, actors, dt):
        self.awake = set()
        for name, seal in self.seals.items():
            x, y = seal['at']
            if seal.get('chime'):
                touched = any(not a.grounded and abs(a.x - x) < 53 and
                              a.y <= y <= a.y + a.COLLIDER_HEIGHT for a in actors)
                self.ringing[name] = 2.8 if touched else max(0, self.ringing.get(name, 0) - dt)
                on = self.ringing[name] > 0
            elif 'trace_from' in seal:
                start = seal['trace_from']
                lane = [a for a in actors if a.grounded and abs(a.y-y) < 8
                        and min(start, x)-48 <= a.x <= max(start, x)+48]
                group = self.tracers.setdefault(name, set())
                group.intersection_update(lane)
                group.update(a for a in lane if abs(a.x-start) <= 25)
                on = any(near(a.x, a.y, (x, y), 25) for a in group)
            else:
                on = any(a.grounded and near(a.x, a.y, (x, y))
                         and (not seal.get('align') or a.last_command.interact_held)
                         and not (seal.get('body') and getattr(a, 'is_echo', False)) for a in actors)
            if on:
                self.awake.add(name)

    def draw(self, camera):
        def sprite(name, point, width, *, tint=None, angle=0, bottom=True):
            image = self.art[name]
            height = width * image.h / image.w
            x, y = point
            if bottom:
                y += height / 2
            if camera:
                x, y = camera.world_to_screen(x, y)
                width, height = camera.transform_size(width), camera.transform_size(height)
                if x < -width or x > camera.width + width:
                    return
            if tint:
                SDL_SetTextureColorMod(image.texture, *tint)
            try:
                image.composite_draw(angle, '', x, y, width, height)
            finally:
                if tint:
                    SDL_SetTextureColorMod(image.texture, 255, 255, 255)

        bright, dim = (255, 245, 211), (123, 110, 147)
        glyph = self.glyphs
        for name, seal in self.seals.items():
            x, y = seal['at']
            on = name in self.awake
            if not seal.get('chime'):
                sprite('down' if on else 'pad', (x, y - 6), 98)
            sprite(glyph[name], (x, y + (0 if seal.get('chime') else 14)), 31, tint=bright if on else dim)
            if 'trace_from' in seal:
                start = seal['trace_from']
                sprite(glyph[name], (start, y + 10), 22)
                for step in range(1, 5):
                    sprite(glyph[name], (start+(x-start)*step/5, y+9), 8 + step * 2)
            if seal.get('align'):
                prompt = self.stage.portals.prompt
                px, py = camera.world_to_screen(x, y+73) if camera else (x, y+73)
                size = camera.transform_size(32) if camera else 32
                prompt.clip_draw(501, 243, 534, 541, px, py, size, size)
        for w in self.wells:
            x = sum(w['span']) / 2
            width = w['span'][1] - w['span'][0]
            sprite('spatial_rift', (x, 23), width * .93, bottom=False)
            if 'switch' in w:
                sprite(glyph[w['switch']], (x, 82), 28,
                       tint=bright if w['switch'] in self.awake else dim)
            dest = w['alternate'] if w.get('switch') in self.awake else w['to']
            sprite('spatial_rift', dest, 164, angle=pi, bottom=False)
            if 'alternate' in w:
                idle = w['to'] if dest == w['alternate'] else w['alternate']
                sprite('spatial_rift', idle, 140, angle=pi, bottom=False, tint=dim)
        if self.seam:
            for x, angle in ((19, pi/2), (self.stage.pixel_width - 19, -pi/2)):
                sprite('spatial_rift', (x, sum(self.seam)/2), self.seam[1]-self.seam[0],
                       angle=angle, bottom=False)
        for index, relay in enumerate(self.relays.values()):
            sprite('sending_bowl', relay['from'], 82)
            sprite('sending_bowl', relay['to'], 75, tint=(137, 237, 255))
            for end in ('from', 'to'):
                x, y = relay[end]
                for mark in range(index + 1):
                    sprite('star_prism', (x + (mark - index / 2) * 16, y + 72), 13)
            for req in relay.get('needs', ()):
                x, y = relay['from']
                sprite(glyph[req], (x, y+92), 24, tint=bright if req in self.awake else dim)
        if self.drop_hint:
            sprite('drop', (self.drop_hint[0], self.drop_hint[1] + 97), 34)
        for star in self.stars:
            ready = set(star.get('needs', ())) <= self.awake | self.lit
            sprite('rift_wand', star['at'], 46, tint=bright if ready else dim)
            x, y = star['at']
            for i, req in enumerate(star.get('needs', ())):
                sprite(glyph.get(req, 'star_altar'), (x + i*26, y+60), 24, tint=bright if ready else dim)
        for x, y in self.cast_pair:
            sprite('rift_wand', (x-44, y+74), 25)
        if self.lens:
            for x, direction in zip(self.lens['span'], (1, -1)):
                for index, size in enumerate((25, 18, 12)):
                    sprite('seal_moon', (x+direction*index*19, 246-12*index), size)
        for gate in self.seal_gates:
            live = gate['seal'] in self.awake
            for x, y in gate['pair']:
                if not live:
                    sprite('rune_portal', (x, y), self.stage.portals.WIDTH, tint=(97, 81, 119))
                sprite(glyph[gate['seal']], (x-42, y+82), 29, tint=bright if live else dim)
        if self.focus_hint:
            sprite('use', self.focus_hint, 40)
        for name, altar in self.altars.items():
            x, y = altar['at']
            sprite('star_altar', (x, y), 83, tint=bright if name in self.lit else (171, 164, 207))
            icons = [(glyph.get(req, 'star_altar'), req in self.awake | self.lit) for req in altar['needs']]
            if altar.get('bearer'):
                icons.append(('star_prism', set(altar.get('received', ())) <= self.sent))
            if altar.get('bearer') == 'echo':
                icons.append(('echo', True))
            for i, (icon, on) in enumerate(icons):
                sprite(icon, (x + (i - (len(icons)-1)/2)*28, y+110), 23, tint=bright if on else dim)

    def draw_exit(self, camera, rect):
        # One star in the arch for each altar, visible from either side of the puzzle.
        left, y, right, _ = rect
        gem = self.art['star_prism']
        if not self.exit_open:
            width = 46 + 3 * sin(self.stage.animation_time*2)
            px, py = (left+right)/2, y+47
            if camera:
                px, py = camera.world_to_screen(px, py)
                width = camera.transform_size(width)
            gem.draw(px, py, width, width * gem.h / gem.w)
        for i, name in enumerate(self.altars):
            x = (left + right) / 2 + (i - (len(self.altars) - 1) / 2) * 29
            px, py = (x, y + 125) if not camera else camera.world_to_screen(x, y + 125)
            size = camera.transform_size(29) if camera else 29
            SDL_SetTextureColorMod(gem.texture, *((255, 245, 205) if name in self.lit else (70, 55, 98)))
            try:
                gem.draw(px, py, size, size * gem.h / gem.w)
            finally:
                SDL_SetTextureColorMod(gem.texture, 255, 255, 255)

    def draw_seal_status(self):
        for i, (name, symbol) in enumerate(self.glyphs.items()):
            image = self.art[symbol]
            color = (255, 255, 255) if name in self.awake else (126, 117, 146)
            SDL_SetTextureColorMod(image.texture, *color)
            try:
                image.draw(108 + i*32, 685, 27, 27)
            finally:
                SDL_SetTextureColorMod(image.texture, 255, 255, 255)
