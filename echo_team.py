"""Independent input tapes and a reversible recording session for the factory."""
from dataclasses import dataclass
from math import atan2, cos, sin

from pico2d import draw_line
from action_recorder import ActionRecorder
from echo_character import EchoCharacter
from game_commands import PlayerCommand
from game_audio import sound
import game_world


@dataclass
class Slot:
    tape: ActionRecorder
    echo: object = None
    preview: object = None


class EchoTeam:
    def __init__(self, player, stage, count, dt):
        self.body = player
        self.stage = stage
        self.dt = dt
        self.slots = [Slot(ActionRecorder(fixed_dt=dt)) for _ in range(count)]
        self.record_index = None
        self.pilot = None
        self.before = None
        self.save()
        self.entry = self.checkpoint

    def actors(self):
        return [self.body] + [
            actor for i, slot in enumerate(self.slots)
            if (actor := self.pilot if i == self.record_index else slot.echo) is not None
        ]

    def _spawn(self, index, **flags):
        tape = self.slots[index].tape
        return EchoCharacter(tape.start_pose, () if flags else tape.frames,
                             self.stage, self.body.sprite_images, self.dt,
                             palette_index=index, **flags)

    def preview(self, index):
        slot = self.slots[index]
        game_world.remove_object(slot.preview)
        slot.preview = None
        if slot.tape.has_recording and slot.echo is None:
            slot.preview = self._spawn(index, preview=True)
            game_world.add_object(slot.preview, 2)

    def release(self, actor):
        self.stage.item_system.drop(actor)
        if self.stage.factory:
            self.stage.factory.release(actor)
        game_world.remove_object(actor)

    def stop(self, index):
        slot = self.slots[index]
        if slot.echo is not None:
            self.release(slot.echo)
            slot.echo = None
            self.preview(index)

    def play(self, index):
        if index >= len(self.slots) or index == self.record_index:
            return
        slot = self.slots[index]
        if slot.echo is not None:
            self.stop(index)
            sound.play('echo_end')
        elif slot.tape.has_recording:
            game_world.remove_object(slot.preview)
            slot.preview = None
            slot.echo = self._spawn(index)
            sound.play(f'replay_{index}')
            game_world.add_object(slot.echo, 3)

    def record(self, index):
        if index >= len(self.slots):
            return
        if self.record_index == index:
            self.finish()
            return
        slot = self.slots[index]
        if self.pilot or slot.echo or not self.stage.can_record_echo(self.body):
            return
        others = [(i, s.echo, s.echo.capture_pose(), s.echo.frame_index,
                   s.echo.last_command, s.echo.animation_time, s.echo.state)
                  for i, s in enumerate(self.slots) if s.echo is not None]
        self.before = (self.body.capture_pose(), self.stage.capture_state(), others,
                       self.saved_tapes())
        slot.tape.start(self.body)
        sound.play(f'record_{index}')
        self.preview(index)
        self.record_index = index
        self.pilot = self._spawn(index, recording=True)
        items = self.stage.item_system
        items.transfer_carried_item(self.body, self.pilot)
        self.pilot.pressed_keys.update(self.body.pressed_keys)
        self.body.pressed_keys.clear()
        self.body.last_command = PlayerCommand()
        self.body._pending_command = None
        self.body.frozen = True
        if self.stage.factory:
            seat = self.stage.factory.operated_by(self.body)
            self.stage.factory.release(self.body)
            if seat:
                seat.operator = self.pilot
        game_world.add_object(self.pilot, 3)

    def finish(self):
        if self.pilot is None:
            return
        index = self.record_index
        sound.play('record_end')
        self.slots[index].tape.stop()
        keys = self.pilot.pressed_keys.copy()
        self.release(self.pilot)
        self.pilot = self.record_index = None
        pose, world, others, _ = self.before
        for i in range(len(self.slots)):
            self.stop(i)
        self.body.restore_pose(pose)
        self.body.frozen = False
        self.body.pressed_keys.update(keys)
        self.stage.restore_state(world)
        for i, echo, echo_pose, cursor, command, animation, state in others:
            echo.restore_pose(echo_pose)
            echo.frame_index, echo.finished = cursor, False
            echo.last_command, echo.animation_time, echo.state = command, animation, state
            self.slots[i].echo = echo
            game_world.add_object(echo, 3)
        for i in range(len(self.slots)):
            self.preview(i)
        self.before = None

    def tick(self, dt):
        auto_finish = False
        if self.pilot:
            auto_finish = self.slots[self.record_index].tape.record(self.pilot.command_for_tick())
        if self.stage.factory:
            self.stage.factory.update_seats(self.actors())
        game_world.update(dt)
        self.stage.update_mechanisms(self.actors(), dt)
        for i, slot in enumerate(self.slots):
            if slot.echo and (slot.echo.finished or slot.echo.sprite_top() < 0):
                self.stop(i)
                sound.play('echo_end')
        if self.pilot and (auto_finish or self.pilot.sprite_top() < 0):
            self.finish()

    def saved_tapes(self):
        return tuple(s.tape.snapshot() for s in self.slots)

    def save(self):
        if self.pilot:
            pose, world, others, tapes = self.before
            owners = [(echo, ep.x, ep.y) for _, echo, ep, *_ in others]
        else:
            pose, world, tapes = self.body.capture_pose(), self.stage.capture_state(), self.saved_tapes()
            owners = [(s.echo, s.echo.x, s.echo.y) for s in self.slots if s.echo]
        self.checkpoint = pose, world, tapes, owners

    def restore(self, *, death=False):
        if self.pilot:
            self.finish()
        for i in range(len(self.slots)):
            self.stop(i)
        pose, world, tapes, owners = self.entry if death else self.checkpoint
        self.body.restore_pose(pose)
        self.stage.restore_state(world)
        for echo, x, y in owners:
            # The saved holder disappears on Z. Drop its item at the saved feet.
            if self.stage.item_system.held_for(echo):
                old = echo.x, echo.y
                echo.x, echo.y = x, y
                self.stage.item_system.drop(echo)
                echo.x, echo.y = old
            if self.stage.factory:
                self.stage.factory.release(echo)
        for i, slot in enumerate(self.slots):
            if not death:
                slot.tape.restore(tapes[i])
            self.preview(i)
        self.stage.update_mechanisms([self.body], 0)

    def draw_arrows(self, camera):
        for i, slot in enumerate(self.slots):
            if not slot.echo:
                continue
            x, y = camera.world_to_screen(slot.echo.x, slot.echo.y + 30)
            w, h = camera.width / 2, camera.height / 2
            if 0 <= x <= 2*w and 0 <= y <= 2*h:
                continue
            dx, dy = x-w, y-h
            scale = min((w-16)/abs(dx) if dx else float('inf'),
                        (h-16)/abs(dy) if dy else float('inf'))
            angle = atan2(dy, dx)
            x, y = w + dx*scale, h + dy*scale
            color = EchoCharacter.PALETTE[i]
            for spread in (-.55, .55):
                for offset in (-1, 0, 1):
                    draw_line(x, y+offset, x-14*cos(angle+spread),
                              y+offset-14*sin(angle+spread), *color)
