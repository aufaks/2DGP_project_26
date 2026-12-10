"""Factory machinery with inlaid freight marks and live circuit lamps."""
from functools import lru_cache
from math import atan2, cos, sin

from pico2d import draw_line, draw_rectangle

from asset_cache import load_image
from factory import ART, CARGO_HEIGHT, TERRAIN_CROPS

MUTED = (150, 170, 183)
AMBER = (255, 200, 115)
TEAL = (115, 244, 211)
CARGO = {'A': 'freight_crate', 'B': 'ballast_crate', 'C': 'freight_crate'}
# Enamel stamps on crates, switches and the hardware they power.
STAMPS = {
    'A': ((105, 226, 250), (((0, 1), (1, 0), (0, -1), (-1, 0), (0, 1)),)),
    'B': (AMBER, (((-1, .65), (1, .65)), ((-1, -.65), (1, -.65)))),
    'C': ((223, 160, 255), (((-1, -.8), (0, 1), (1, -.8), (-1, -.8)),)),
    'P1': ((140, 228, 160), (((-1, 0), (0, 1), (1, 0)),)),
    'P2': ((136, 191, 255), (((-1, 0), (0, -1), (1, 0)),)),
    'V1': (AMBER, (((.45, 1), (-.65, 0), (.55, 0), (-.45, -1)),)),
    'V2': ((229, 156, 239), (((-.6, 1), (-.6, -1)), ((.6, 1), (.6, -1)))),
    'ID': ((236, 230, 206), (((-.8, -.9), (-.8, -.4), (0, 0), (.8, -.4), (.8, -.9)),
                              ((-.4, .55), (0, 1), (.4, .55), (0, .1), (-.4, .55)))),
    'echo': ((120, 185, 245), (((-.9, -.8), (-.4, .8), (.4, .8), (.9, -.8), (-.9, -.8)),
                                ((-1, 1), (1, -1)))),
}


@lru_cache(maxsize=None)
def art(name):
    return load_image(str(ART / (name+'.png')))




class FactoryView:
    def __init__(self, factory):
        self.f = factory
        self.camera = None
        self.dock_signals = {dock: [] for dock in factory.docks}
        circuits = [factory.exit_requires, *(p['requires'] for p in factory.pits),
                    *(crane.requires for crane in factory.cranes)]
        for group in circuits:
            for signal in group:
                _, sep, dock = signal.partition('@')
                if sep and signal not in self.dock_signals[dock]:
                    self.dock_signals[dock].append(signal)

    def sprite(self, name, x, bottom, width, source=None):
        im = art(name)
        sw, sh = source[2:] if source else (im.w, im.h)
        height = width * sh / sw
        sx, sy = self.camera.world_to_screen(x, bottom + height/2)
        z = self.camera.zoom
        if sx+width*z/2 < 0 or sx-width*z/2 > self.camera.width:
            return
        if source:
            im.clip_draw(*source, sx, sy, width*z, height*z)
        else:
            im.draw(sx, sy, width*z, height*z)

    def strip(self, name, left, right, top, unit):
        im = art(name)
        px, py, sw, sh = TERRAIN_CROPS.get(name, (0, 0, im.w, im.h))
        height = unit*sh/sw
        while left < right-.01:
            width = min(unit, right-left)
            crop = (px, py, max(1, round(sw*width/unit)), sh)
            self.sprite(name, left+width/2, top-height, width, crop)
            left += width

    def inset(self, x, y, w, h, color):
        left, bottom = self.camera.world_to_screen(x-w/2, y-h/2)
        right, top = self.camera.world_to_screen(x+w/2, y+h/2)
        draw_rectangle(left, bottom, right, top, *color, filled=True)

    def stamp(self, symbol, x, y, radius=6):
        color, strokes = STAMPS[symbol]
        self.inset(x, y, radius*2+5, radius*2+5, (27, 39, 46))
        for points in strokes:
            for (a,b), (c,d) in zip(points, points[1:]):
                for offset in (0, 1):
                    self.wire(x+a*radius, y+b*radius+offset,
                              x+c*radius, y+d*radius+offset, color)

    def contacts(self, signals, x, y):
        for i, signal in enumerate(signals):
            sx = x + (i-(len(signals)-1)/2)*19
            self.stamp(signal.split('@')[0], sx, y)
            lit = signal in self.f.live
            self.inset(sx, y-9, 14 if lit else 5, 3, TEAL if lit else (110, 94, 73))

    def wire(self, x1, y1, x2, y2, color):
        a, b = self.camera.world_to_screen(x1, y1)
        c, d = self.camera.world_to_screen(x2, y2)
        draw_line(a,b,c,d,*color)

    def draw(self, camera):
        self.camera = camera
        f, ground = self.f, self.f.FLOOR
        for left, _, right, top in f.ground:
            a, b = left, right
            for is_left in (True, False):
                if (is_left and left == 0) or (not is_left and right == f.width):
                    continue
                name = 'pit_edge_drop_left' if is_left else 'pit_edge_drop_right'
                px, py, sw, sh = TERRAIN_CROPS[name]
                full_width = top * sw / sh
                # Share a narrow island between its two finished cliff faces.
                room = right-left
                if left > 0 and right < f.width:
                    room /= 2
                width = min(full_width, room)
                pixels = min(sw, round(sw*width/full_width))
                crop = (px if is_left else px+sw-pixels, py, pixels, sh)
                x = left+width/2 if is_left else right-width/2
                self.sprite(name, x, 0, width, crop)
                if is_left:
                    a += width
                else:
                    b -= width
            self.strip('floor_continuous', a, b, top, top*3)
        for name, (l, b, r, t) in f.pillars:
            self.sprite(name, (l+r)/2, b, r-l, TERRAIN_CROPS[name])
        for pit in f.pits:
            left, right = pit['left'], pit['right']
            ready = f.powered(pit['requires'])
            if ready:
                self.strip('service_catwalk', left, right, ground, 115)
            self.contacts(pit['requires'], left-25, ground-28)
        limit = f.data.get('record_until')
        if limit:
            for y in range(ground, 740, 28):
                self.wire(limit, y, limit, y+13, (109, 144, 198))
            self.sprite('beam_emitter', limit, ground, 43)
            self.stamp('echo', limit, ground+15)
        for name, (x, y) in f.pads.items():
            pressed = name in f.live
            self.sprite('pressure_pad', x, y-15-(3 if pressed else 0), 84)
            self.contacts([name], x, y-12)
        for name, (x, y) in f.sockets.items():
            self.sprite('battery_socket', x, y, 56)
            self.contacts([name], x, y+12)
        for dock, (x, y) in f.docks.items():
            self.sprite('cargo_trolley', x, y, 89)
            self.contacts(self.dock_signals[dock], x, y+13)
            if any(signal in f.exit_requires for signal in self.dock_signals[dock]):
                self.exit_mark(x+29, y+16)
            if dock in f.freight:
                self.cargo(f.freight[dock], x, y+25)
        for c in f.cranes:
            left = min(f.docks[d][0] for d in c.docks)-53
            right = max(f.docks[d][0] for d in c.docks)+53
            # Only the rail repeats. Each terminus keeps its original end post.
            rail = art('crane_gantry')
            scale = .52
            for anchor in (left+19, right-19):
                for offset in (-4, 4):
                    self.wire(anchor+offset, c.rail_y+43, anchor+offset, 900, (96, 113, 121))
                for y in range(int(c.rail_y)+54, 900, 52):
                    self.wire(anchor-5, y, anchor+5, y+6, (171, 156, 121))
            region = (88, 140, 425, 63)
            x = left + 88*scale
            end = right-(rail.w-513)*scale
            while x < end-.01:
                width = min(region[2]*scale, end-x)
                crop = (*region[:2], max(1, round(width/scale)), region[3])
                self.sprite('crane_gantry', x+width/2, c.rail_y+7, width, crop)
                x += width
            for x, src_x, w in [(left, 0, 88), (end, 513, rail.w-513)]:
                self.sprite('crane_gantry', x+w*scale/2, c.rail_y+7-140*scale,
                            w*scale, (src_x, 0, w, rail.h))
            hook = c.rail_y-64-c.reach
            self.wire(c.x-3, c.rail_y, c.x-3, hook+20, MUTED)
            self.wire(c.x+3, c.rail_y, c.x+3, hook+20, MUTED)
            self.sprite('crane_carriage', c.x, c.rail_y-24, 72)
            self.sprite('crane_grabber', c.x, hook, 32)
            if c.load:
                self.cargo(c.load, c.x, hook-CARGO_HEIGHT[c.load])
            x, y = c.console
            self.sprite('crane_console', x, y, 96)
            self.contacts(c.requires, x+21, y+32)
            light = TEAL if c.operator and f.powered(c.requires) else (110, 131, 141)
            for i, dock in enumerate(c.docks):
                stop_x = f.docks[dock][0]
                lamp = light if abs(stop_x-c.x)<22 else (64, 80, 86)
                self.inset(stop_x, c.rail_y+16, 11, 5, lamp)
                self.inset(x+24+(i-(len(c.docks)-1)/2)*8, y+51, 6, 4, lamp)
            self.inset(c.x, c.rail_y-10, 18, 4, light)
        if f.scanner:
            scan = f.scanner
            x = scan['x']
            self.sprite('sentry_mount', x, ground, 56)
            y = ground+68
            dx = f.tracked.x-x if f.tracked else 1
            dy = f.tracked.y+40-y if f.tracked else 0
            tilt = atan2(dy, abs(dx))
            head = art('sentry_head')
            sx, sy = camera.world_to_screen(x, y)
            width = 63*camera.zoom
            head.clip_composite_draw(0, 0, head.w, head.h, -tilt if dx<0 else tilt,
                                     'h' if dx<0 else '', sx, sy, width, width*head.h/head.w)
            for marker in range(*scan['danger'], 28):
                self.wire(marker, ground-3, marker+12, ground-10, (236, 147, 63))
            if f.tracked:
                warning = (254, 84, 78) if f.lock_time else AMBER
                lens = x + (24 if dx>=0 else -24)*cos(tilt)
                self.wire(lens, y+24*sin(tilt), f.tracked.x, f.tracked.y+40, warning)
        if f.inspection:
            x = f.inspection['x']
            base = ground+109
            while base < 900:
                self.sprite('support_column', x, base, 96)
                base += 96*528/175-3
            self.door(x, f.inspection_opening)
            self.contacts(f.inspection['release'], x, ground+115)
        center = f.width-71.5
        self.door(center, f.shutter)
        self.contacts(f.exit_requires, center, ground+117)
        self.exit_mark(center+57, ground+71)
        if f.socket_hint is not None:
            x, y = f.sockets[f.socket_hint]
            sx, sy = camera.world_to_screen(x, y+116)
            size = camera.transform_size(40)
            art('../stage23_key_f').draw(sx, sy, size, size)
        c = f.console_hint
        if c is not None:
            x, y = camera.world_to_screen(c.console[0], c.console[1]+118)
            size = camera.transform_size(36)
            if c.operator is None:
                art('../interact_prompt_circle').clip_draw(501, 243, 534, 541, x, y, size, size)
            elif f.powered(c.requires):
                keys = art('crane_controls')
                cell = keys.w // 4
                # The sprite sheet stores A, D, S, E. Display A, S, D, E.
                for position, frame in enumerate((0, 2, 1, 3)):
                    keys.clip_draw(frame*cell, 0, cell, keys.h,
                                   x+(position-1.5)*size, y, size, size)

    def exit_mark(self, x, y):
        self.wire(x-5, y+5, x+1, y, TEAL)
        self.wire(x+1, y, x-5, y-5, TEAL)
        self.wire(x+1, y+5, x+7, y, TEAL)
        self.wire(x+7, y, x+1, y-5, TEAL)

    def door(self, center, opening):
        ground = self.f.FLOOR
        if opening < 1:
            im = art('door_shutter')
            rows = max(1, round(im.h*(1-opening)))
            self.sprite('door_shutter', center, ground+109*opening, 96, (0, 0, im.w, rows))
        self.sprite('door_frame', center, ground-2, 143)

    def cargo(self, code, x, y):
        self.sprite(CARGO[code], x, y, 69 if code == 'B' else 50)
        self.stamp(code, x, y+CARGO_HEIGHT[code]/2, 9)

