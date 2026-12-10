"""Rail cranes, freight sockets and live electrical interlocks in World 3."""
from dataclasses import dataclass
from pathlib import Path

ART = Path(__file__).resolve().parent / 'sprite' / 'world_03'
CARGO_HEIGHT = {'A': 50*293/271, 'B': 69*344/581, 'C': 50*293/271}
# Native pixel crops, in Pico2D's bottom-left coordinates.
TERRAIN_CROPS = {
    'pit_edge_drop_left': (3, 5, 552, 284),
    'pit_edge_drop_right': (5, 5, 553, 284),
    'service_catwalk': (5, 0, 585, 140),
    'pillar_low': (7, 4, 511, 245),
    'pillar_tall': (7, 4, 430, 483),
}


@dataclass
class Crane:
    name: str
    docks: tuple
    console: tuple
    rail_y: float
    requires: tuple
    x: float
    load: str = ''
    operator: object = None
    reach: float = 0.0
    operation: str = ''
    destination: str = ''
    direction: int = 0


class Factory:
    FLOOR = 174
    SPEED = 550
    WINCH_SPEED = 570

    def __init__(self, data, width):
        self.data = data
        self.width = width
        self.docks = {key: tuple(pos) for key, pos in data['docks'].items()}
        self.freight = dict(data['freight'])  # dock -> crate code
        self.pads = data.get('pads', {})
        self.body_pads = set(data.get('body_pads', ()))
        self.sockets = data.get('sockets', {})
        self.installed_cells = {}
        self.console_hint = None
        self.socket_hint = None
        self.exit_requires = data['exit']
        self.shutter = 0.0
        self.inspection = data.get('inspection')
        self.inspection_opening = 0.0
        self.scanner = data.get('scanner')
        self.tracked = None
        self.lock_time = 0.0
        self.pits = data.get('pits', [])
        self.ground = []
        left = 0
        for pit in self.pits:
            self.ground.append((left, 0, pit['left'], self.FLOOR))
            left = pit['right']
        self.ground.append((left, 0, width, self.FLOOR))
        self.pillars = []
        for kind, x, height in data.get('pillars', []):
            _, _, sw, sh = TERRAIN_CROPS[kind]
            ratio = sw/sh
            half = height * ratio / 2
            self.pillars.append((kind, (x-half, self.FLOOR, x+half, self.FLOOR+height)))
        self.cranes = []
        for spec in data['cranes']:
            docks = tuple(spec['docks'])
            self.cranes.append(Crane(spec['id'], docks, tuple(spec['console']),
                                     spec['rail_y'], tuple(spec.get('requires', [])),
                                     self.docks[spec.get('start', docks[0])][0]))
        self.live = set()
        self.refresh([], None)
        self.view = None

    def powered(self, needs):
        return all(signal in self.live for signal in needs)

    @property
    def exit_open(self):
        return self.shutter >= 1

    @property
    def shutter_rect(self):
        center = self.width - 71.5
        return (center-48, self.FLOOR + self.shutter*109,
                center+48, self.FLOOR+109)

    def hazardous_to(self, actor):
        return (self.scanner is not None and self.tracked is actor
                and self.lock_time >= self.scanner['delay']
                and not getattr(actor, 'is_echo', False))

    @property
    def barriers(self):
        rects = [] if self.exit_open else [self.shutter_rect]
        if self.inspection:
            x = self.inspection['x']
            lintel = self.FLOOR + 109
            rects.append((x-48, lintel, x+48, 900))
            if self.inspection_opening < 1:
                bottom = self.FLOOR + self.inspection_opening*109
                rects.append((x-48, bottom, x+48, lintel))
        return rects

    def door_motion(self, opening, center, powered, actors, dt):
        if powered:
            return min(1, opening+4*dt)
        occupied = any(abs(a.x-center) < 48+a.COLLIDER_WIDTH/2
                       and a.y < self.FLOOR+109 for a in actors)
        return opening if occupied else max(0, opening-4*dt)

    @property
    def bridges(self):
        return [(pit['left'], self.FLOOR-22, pit['right'], self.FLOOR)
                for pit in self.pits if self.powered(pit['requires'])]

    def refresh(self, actors, items):
        self.live = {f'{cargo}@{dock}' for dock, cargo in self.freight.items()}
        for name, (x, y) in self.pads.items():
            if any(a.grounded and abs(a.x-x) <= 41 and abs(a.y-y) < 3
                   and (name not in self.body_pads or not getattr(a, 'is_echo', False))
                   for a in actors):
                self.live.add(name)
        if items:
            self.installed_cells = {name: cell for name, cell in self.installed_cells.items()
                                    if cell in items.items}
            self.live.update(self.installed_cells)

    def socket_for(self, actor, items):
        if getattr(items.held_for(actor), 'item_id', None) != 'cell' or self.operated_by(actor):
            return None
        for name, (x, y) in self.sockets.items():
            if (self.installed_cells.get(name) not in items.items
                    and abs(actor.x-x) <= 48 and abs(actor.y-y) <= 20):
                return name
        return None

    def insert_cell(self, actor, items):
        name = self.socket_for(actor, items)
        if name is None:
            return
        cell = items.held_for(actor)
        x, y = self.sockets[name]
        left, bottom, right, top = cell.rect
        half = (right-left)/2
        items.drop(actor)
        cell.rect = (x-half, y+12, x+half, y+12+top-bottom)
        self.installed_cells[name] = cell

    @staticmethod
    def near_console(actor, crane):
        x, y = crane.console
        return actor.grounded and abs(actor.x-x) < 44 and abs(actor.y-y) < 4

    def release(self, actor):
        if self.tracked is actor:
            self.tracked, self.lock_time = None, 0.0
        for crane in self.cranes:
            if crane.operator is actor:
                crane.operator = None
                crane.direction = 0
                crane.destination = ''

    def operated_by(self, actor):
        return next((c for c in self.cranes if c.operator is actor), None)

    def update_seats(self, actors):
        # Resolve claims before movement, in body/slot priority order.
        for actor in actors:
            if actor.frozen:
                continue
            replay = getattr(actor, 'is_echo', False) and not actor.recording
            if replay:
                command = actor.frames[actor.frame_index]
                initial = actor.starting_crane if actor.frame_index == 0 else None
            else:
                command = actor.command_for_tick()
                initial = None
            if not (command.interact_pressed or initial):
                continue
            seat = self.operated_by(actor)
            if seat and command.interact_pressed:
                seat.operator, seat.direction, seat.destination = None, 0, ''
                continue
            if initial and command.interact_pressed:
                # The first recorded press stepped out of the original seat.
                continue
            for c in self.cranes:
                if (c.operator is None and (not initial or initial == c.name)
                        and self.near_console(actor, c)):
                    c.operator = actor
                    break

    def update(self, actors, items, dt):
        self.refresh(actors, items)
        pilot = next((a for a in actors if getattr(a, 'recording', False)), actors[0] if actors else None)
        self.console_hint = self.socket_hint = None
        if pilot is not None:
            self.console_hint = self.operated_by(pilot) or next(
                (c for c in self.cranes if c.operator is None and self.near_console(pilot, c)), None)
            self.socket_hint = self.socket_for(pilot, items) if items else None
        staffed = sorted((c for c in self.cranes if c.operator is not None),
                         key=lambda c: actors.index(c.operator))
        for c in staffed:
            if self.powered(c.requires):
                self.drive(c, c.operator.last_command, dt)
        self.refresh(actors, items)

        self.shutter = self.door_motion(self.shutter, self.width-71.5,
                                        self.powered(self.exit_requires), actors, dt)
        if self.inspection:
            signal = any(p in self.live for p in self.inspection['release'])
            self.inspection_opening = self.door_motion(
                self.inspection_opening, self.inspection['x'], signal, actors, dt)
        if self.scanner:
            scan = self.scanner
            candidates = [a for a in actors if scan['left'] <= a.x <= scan['right']]
            nearest = min(candidates, key=lambda a: abs(a.x-scan['x']), default=None)
            if nearest is not self.tracked:
                self.tracked, self.lock_time = nearest, 0.0
            if nearest is not None and scan['danger'][0] <= nearest.x <= scan['danger'][1]:
                self.lock_time += dt
            else:
                self.lock_time = 0.0

    def drive(self, c, command, dt):
        # One directional press selects the next station.
        if c.operation:
            dock = min(c.docks, key=lambda d: abs(self.docks[d][0]-c.x))
            if c.operation == 'raise':
                c.reach = max(0, c.reach-self.WINCH_SPEED*dt)
                if c.reach == 0:
                    c.operation = ''
                return
            code = c.load or self.freight.get(dock, 'A')
            length = c.rail_y - 64 - self.docks[dock][1] - 25 - CARGO_HEIGHT[code]
            c.reach = min(length, c.reach+self.WINCH_SPEED*dt)
            if c.reach >= length:
                if c.operation == 'pick' and not c.load and dock in self.freight:
                    c.load = self.freight.pop(dock)
                elif c.operation == 'place' and c.load and dock not in self.freight:
                    self.freight[dock], c.load = c.load, ''
                c.operation = 'raise'
            return
        axis = command.move_x
        if not axis:
            c.direction = 0
            c.destination = ''
        elif axis != c.direction:
            candidates = [d for d in c.docks if (self.docks[d][0]-c.x)*axis > 1]
            c.destination = min(candidates, key=lambda d: abs(self.docks[d][0]-c.x),
                                default='')
            c.direction = axis
        if axis and c.destination:
            target = self.docks[c.destination][0]
            c.x += max(-self.SPEED*dt, min(self.SPEED*dt, target-c.x))
        if command.winch_pressed and not axis:
            dock = min(c.docks, key=lambda d: abs(self.docks[d][0]-c.x))
            if abs(c.x-self.docks[dock][0]) > 22:
                return
            c.x = self.docks[dock][0]
            if not c.load and dock in self.freight:
                c.operation = 'pick'
            elif c.load and dock not in self.freight:
                c.operation = 'place'

    def snapshot(self):
        return (dict(self.freight), set(self.live),
                [vars(c).copy() for c in self.cranes], self.shutter, self.inspection_opening,
                self.tracked, self.lock_time, self.installed_cells.copy())

    def restore(self, state):
        (freight, live, cranes, self.shutter, self.inspection_opening,
         self.tracked, self.lock_time, installed_cells) = state
        self.installed_cells = installed_cells.copy()
        self.console_hint = self.socket_hint = None
        self.freight, self.live = freight.copy(), live.copy()
        for c, values in zip(self.cranes, cranes):
            vars(c).update(values)

    def draw(self, camera):
        if self.view is None:
            from factory_view import FactoryView
            self.view = FactoryView(self)
        self.view.draw(camera)
