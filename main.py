import ctypes
import time

import pico2d
from pico2d import *
from pico2d import pico2d as pico2d_core
from sdl2 import (
    SDL_GetRendererOutputSize, SDL_GetWindowSize, SDL_RenderClear,
    SDL_RenderSetScale, SDL_SetRenderDrawColor,
)

import game_world
from game_audio import sound
import main_character
from action_recorder import ActionRecorder
from camera import Camera, OffsetCamera
from echo_character import EchoCharacter
from echo_team import EchoTeam
from game_commands import PlayerCommand
from echo_slot_ui import EchoSlotUI, load_echo_slot_font
from item_slot_ui import ItemSlotUI
from game_over_effect import GameOverEffect
from hold_action_effect import draw_hold_action_effect
from hold_key_tracker import HoldKeyTracker
from pause_menu import PauseMenu
from settings_menu import SettingsMenu
from recording_effect import draw_recording_effect
from screen_edge_effect import ScreenEdgeEffect
from stage_background import StageBackground
from stage_map import StageMap
from stage_progress import StageProgress, next_stage, stage_path
from stage_select import StageSelect
from title_screen import TitleScreen

player = None
level_map = None
stage_background = None
FIXED_DT = 1 / 60
HOLD_DURATION_SECONDS = 1.0
action_recorder = ActionRecorder(fixed_dt=FIXED_DT)
recording_item_id = None
recording_palette_index = 0
active_echo = None
echo_team = None
active_echo_hotkey = None
recording_echo = None
recording_hotkey = None
recording_stage_state = None
echo_start_preview = None
saved_player_position = None
saved_player_recording = None
saved_player_recording_item_id = None
saved_player_recording_palette_index = 0
saved_stage_state = None
saved_player_actor = None
saved_echo_position = None
saved_echo_stage_state = None
hotkey_keys_down = set()
hold_key_tracker = HoldKeyTracker(HOLD_DURATION_SECONDS)
hold_action_effect = None
HOLD_EFFECT_DURATION = 0.65
GAME_OVER_DURATION = 0.6
camera = Camera(1280, 720, zoom=1.0)
echo_slot_font = None
echo_slot_ui = None
item_slot_ui = None
world_number = 1
stage_number = 1
game_complete = False
screen = 'game'
title_screen = None
stage_select = None
progress = StageProgress()
pause_menu = None
settings_menu = None
game_over_effect = None
screen_edge_effect = None
game_over_elapsed = 0.0
stage_entry_target_x = 0.0
window_size = (1280, 720)
RECORDING_HOTKEYS = {
    SDLK_i: 0,
    SDLK_o: 1,
    SDLK_p: 2,
}
PLAYBACK_HOTKEYS = {
    SDLK_j: 0,
    SDLK_k: 1,
    SDLK_l: 2,
}
ECHO_HOTKEYS = set(RECORDING_HOTKEYS) | set(PLAYBACK_HOTKEYS)


def configure_game_window():
    SDL_SetWindowResizable(pico2d.window, True)


def update_window_scale():
    global window_size
    w, h = ctypes.c_int(), ctypes.c_int()
    output_w, output_h = ctypes.c_int(), ctypes.c_int()
    SDL_GetWindowSize(pico2d.window, ctypes.byref(w), ctypes.byref(h))
    if w.value <= 0 or h.value <= 0:
        return
    if SDL_GetRendererOutputSize(pico2d_core.renderer, ctypes.byref(output_w),
                                 ctypes.byref(output_h)) != 0:
        raise RuntimeError('Could not read the renderer size.')
    if output_w.value > 0 and output_h.value > 0:
        SDL_RenderSetScale(pico2d_core.renderer, output_w.value / 1280,
                           output_h.value / 720)
        window_size = (w.value, h.value)


def to_game_mouse_coordinates(x, y, width, height):
    return int(x * 1280 / width), int(y * 720 / height)


def clear_game_canvas():
    SDL_SetRenderDrawColor(pico2d_core.renderer, 0, 0, 0, 255)
    SDL_RenderClear(pico2d_core.renderer)


def stop_recording():
    global recording_echo, recording_hotkey, saved_echo_position
    global recording_stage_state, saved_echo_stage_state

    action_recorder.stop()
    recording_hotkey = None
    if recording_echo is not None:
        sound.play('record_end')
        if player is not None:
            player.pressed_keys.update(recording_echo.pressed_keys)
            player.frozen = False
            player._pending_command = None
            player._jump_pressed = False
        if level_map is not None and hasattr(level_map, 'item_system'):
            level_map.item_system.remove_echo_items(recording_echo)
        game_world.remove_object(recording_echo)
        recording_echo = None
        if recording_stage_state is not None and level_map is not None:
            level_map.restore_state(recording_stage_state)
        add_echo_start_preview()
    recording_stage_state = None
    saved_echo_position = None
    saved_echo_stage_state = None


def start_recording(palette_index=0, hotkey=None):
    global recording_echo, recording_hotkey, recording_item_id
    global recording_palette_index
    global saved_echo_position, echo_start_preview
    global recording_stage_state, saved_echo_stage_state

    if level_map is not None and hasattr(level_map, 'can_record_echo') and \
            not level_map.can_record_echo(player):
        return
    item_system = getattr(level_map, 'item_system', None)
    held_item = (item_system.held_for(player)
                 if item_system is not None else None)
    recording_item_id = held_item.item_id if held_item is not None else None
    recording_palette_index = palette_index
    if echo_start_preview is not None:
        if level_map is not None and hasattr(level_map, 'item_system'):
            level_map.item_system.remove_echo_items(echo_start_preview)
        game_world.remove_object(echo_start_preview)
        echo_start_preview = None
    recording_stage_state = (level_map.capture_state()
                             if level_map is not None and hasattr(level_map, 'capture_state')
                             else None)
    action_recorder.start(player)
    sound.play(f'record_{palette_index}')
    recording_hotkey = hotkey
    saved_echo_position = None
    saved_echo_stage_state = None
    recording_echo = EchoCharacter(
        action_recorder.start_pose,
        (),
        level_map,
        player.sprite_images,
        fixed_dt=FIXED_DT,
        palette_index=palette_index,
        recording=True,
    )
    recording_echo.pressed_keys.update(player.pressed_keys)
    create_recorded_item_hologram(recording_echo)
    player.pressed_keys.clear()
    player._pending_command = None
    player._jump_pressed = False
    player.last_command = PlayerCommand()
    player.frozen = True
    player.freeze_effect_time = 0.0
    game_world.add_object(recording_echo, 3)


def create_recorded_item_hologram(actor):
    item_system = getattr(level_map, 'item_system', None)
    item = (item_system.find_source_item(recording_item_id)
            if item_system is not None and recording_item_id is not None else None)
    if item is not None:
        item_system.create_hologram_copy(
            actor, item, actor.PALETTE[actor.palette_index])


def stop_echo_playback():
    global active_echo, active_echo_hotkey

    if active_echo is not None:
        sound.play('echo_end')
        if level_map is not None and hasattr(level_map, 'item_system'):
            level_map.item_system.remove_echo_items(active_echo)
            level_map.item_system.drop(active_echo)
        game_world.remove_object(active_echo)
    active_echo = None
    active_echo_hotkey = None


def add_echo_start_preview():
    global echo_start_preview

    if player is not None and action_recorder.has_recording:
        echo_start_preview = EchoCharacter(
            action_recorder.start_pose, (), level_map, player.sprite_images,
            palette_index=recording_palette_index,
            preview=True,
        )
        create_recorded_item_hologram(echo_start_preview)
        game_world.add_object(echo_start_preview, 2)


def pause_game():
    global screen

    for actor in echo_team.actors() if echo_team else (player, active_echo, recording_echo):
        if actor is not None:
            actor.pressed_keys.clear()
            actor._pending_command = None
            actor._jump_pressed = False
            actor._interact_pressed = False
            actor._winch_pressed = False
    hold_key_tracker.reset()
    hotkey_keys_down.clear()
    pause_menu.selected = 0
    sound.play('pause')
    screen = 'pause'


def enter_saved_stage(world, stage):
    global world_number, stage_number, game_complete, screen
    world_number, stage_number = world, stage
    game_complete = False
    reset_world(play_entry=True)
    progress.enter(world, stage)
    screen = 'stage_entry'


def handle_events():
    global running, active_echo, active_echo_hotkey, recording_hotkey
    global recording_item_id, saved_player_actor
    global saved_player_recording_item_id
    global recording_palette_index, saved_player_recording_palette_index
    global saved_player_position, saved_echo_position
    global saved_player_recording, saved_stage_state, saved_echo_stage_state, echo_start_preview
    global hold_action_effect, screen, world_number, stage_number, game_complete

    event_list = get_events()
    for key in hold_key_tracker.ready_keys(time.perf_counter()) if screen == 'game' else ():
        if echo_team:
            if key == SDLK_c:
                echo_team.save()
                sound.play('save')
                hold_action_effect = ('save', time.perf_counter())
            elif key == SDLK_z:
                echo_team.restore()
                sound.play('rewind')
                hold_action_effect = ('restore', time.perf_counter())
            continue
        controlled_actor = recording_echo or player
        if key == SDLK_c and controlled_actor is not None:
            current_stage_state = (
                level_map.capture_state()
                if level_map is not None and hasattr(level_map, 'capture_state')
                else None
            )
            if recording_echo is not None:
                saved_echo_position = controlled_actor.capture_position()
                saved_echo_stage_state = current_stage_state
            else:
                saved_stage_state = current_stage_state
                saved_player_position = controlled_actor.capture_position()
                saved_player_recording = action_recorder.snapshot()
                saved_player_recording_item_id = recording_item_id
                saved_player_recording_palette_index = recording_palette_index
                saved_player_actor = controlled_actor
            hold_action_effect = ('save', time.perf_counter())
            sound.play('save')
        elif (
            key == SDLK_z
            and controlled_actor is not None
        ):
            if recording_echo is not None and saved_echo_position is None:
                stop_recording()
                controlled_actor = player

            saved_position = (saved_echo_position if recording_echo is not None
                              else saved_player_position)
            if saved_position is not None:
                sound.play('rewind')
                controlled_actor.restore_position(saved_position)
                restored_stage_state = (saved_echo_stage_state if recording_echo is not None
                                        else saved_stage_state)
                if (restored_stage_state is not None and level_map is not None
                        and hasattr(level_map, 'restore_state')):
                    level_map.restore_state(restored_stage_state)
                    item_system = getattr(level_map, 'item_system', None)
                    if (item_system is not None
                            and item_system.owner is saved_player_actor):
                        item_system.owner = controlled_actor
                if recording_echo is None and saved_player_recording is not None:
                    if active_echo is not None:
                        stop_echo_playback()
                    if echo_start_preview is not None:
                        if level_map is not None and hasattr(level_map, 'item_system'):
                            level_map.item_system.remove_echo_items(echo_start_preview)
                        game_world.remove_object(echo_start_preview)
                        echo_start_preview = None
                    action_recorder.restore(saved_player_recording)
                    recording_item_id = saved_player_recording_item_id
                    recording_palette_index = saved_player_recording_palette_index
                    add_echo_start_preview()
                hold_action_effect = ('restore', time.perf_counter())

    for event in event_list:
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            event.x, event.y = to_game_mouse_coordinates(
                event.x, event.y, *window_size)
        if event.type == SDL_QUIT:
            running = False
        elif screen in ('game_over', 'stage_exit', 'stage_entry'):
            continue
        elif screen == 'title':
            action = sound.menu_event(title_screen, event, 'title')
            if action == 'start':
                stage_select.show_worlds()
                screen = 'select'
            elif action == 'unlock_all':
                progress.unlock_all()
            elif action == 'resume' and progress.resume_stage:
                enter_saved_stage(*progress.resume_stage)
            elif action == 'settings':
                settings_menu.open(screen)
                screen = 'settings'
            elif action == 'quit':
                running = False
        elif screen == 'select':
            action = sound.menu_event(stage_select, event, 'select')
            if action is not None:
                if action[0] == 'title':
                    title_screen.focus_default()
                    screen = 'title'
                elif action[0] == 'play':
                    enter_saved_stage(*action[1:])
                elif action[0] == 'reset':
                    game_complete = False
                    world_number = stage_number = 1
        elif screen == 'pause':
            action = sound.menu_event(pause_menu, event, 'pause')
            if action == 'continue':
                screen = 'game'
            elif action == 'restart':
                reset_world()
                screen = 'game'
            elif action == 'settings':
                settings_menu.open(screen)
                screen = 'settings'
            elif action == 'stage_select':
                stage_select.show_stages(world_number)
                stage_select.stage = stage_number
                screen = 'select'
            elif action == 'title':
                if title_screen is not None:
                    title_screen.focus_default()
                screen = 'title'
        elif screen == 'settings':
            if sound.menu_event(settings_menu, event, screen) == 'back':
                sound.save_volumes()
                screen = settings_menu.origin
        elif (
            screen == 'game'
            and event.type == SDL_KEYDOWN
            and event.key == SDLK_ESCAPE
        ):
            pause_game()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            stage_select.show_stages(world_number)
            stage_select.stage = stage_number
            screen = 'select'
        elif event.type == SDL_KEYDOWN and event.key == SDLK_r:
            sound.play('rewind')
            reset_world()
            screen = 'game'
        elif event.type == SDL_KEYDOWN and event.key in (SDLK_c, SDLK_z):
            hold_key_tracker.key_down(event.key, time.perf_counter())
        elif event.type == SDL_KEYUP and event.key in (SDLK_c, SDLK_z):
            hold_key_tracker.key_up(event.key)
        elif event.type == SDL_KEYDOWN and event.key in ECHO_HOTKEYS:
            if event.key not in hotkey_keys_down:
                hotkey_keys_down.add(event.key)
                if level_map is None or not level_map.echo_unlocked:
                    continue
                if echo_team:
                    if event.key in RECORDING_HOTKEYS:
                        echo_team.record(RECORDING_HOTKEYS[event.key])
                    else:
                        echo_team.play(PLAYBACK_HOTKEYS[event.key])
                    continue
                if event.key not in (SDLK_i, SDLK_j):
                    continue
                if event.key in RECORDING_HOTKEYS and active_echo is None:
                    if action_recorder.is_recording:
                        if event.key == recording_hotkey:
                            stop_recording()
                    elif player is not None:
                        start_recording(
                            palette_index=RECORDING_HOTKEYS[event.key],
                            hotkey=event.key,
                        )
                elif event.key in PLAYBACK_HOTKEYS and active_echo is not None:
                    if event.key == active_echo_hotkey:
                        stop_echo_playback()
                elif event.key in PLAYBACK_HOTKEYS and recording_echo is None and \
                        action_recorder.has_recording:
                    active_echo = EchoCharacter(
                        action_recorder.start_pose,
                        action_recorder.frames,
                        level_map,
                        player.sprite_images,
                        fixed_dt=FIXED_DT,
                        palette_index=PLAYBACK_HOTKEYS[event.key],
                    )
                    active_echo_hotkey = event.key
                    sound.play(f'replay_{PLAYBACK_HOTKEYS[event.key]}')
                    create_recorded_item_hologram(active_echo)
                    game_world.add_object(active_echo, 3)
        elif event.type == SDL_KEYUP and event.key in hotkey_keys_down:
            hotkey_keys_down.discard(event.key)
        else:
            controlled_actor = (echo_team.pilot if echo_team else recording_echo) or player
            if controlled_actor is not None:
                controlled_actor.handle_event(event)



def reset_world(
    *, keep_recording=False, play_entry=False, preserve_checkpoint=False
):
    global player, level_map, stage_background, active_echo, active_echo_hotkey
    global recording_echo, recording_hotkey
    global recording_item_id, saved_player_recording_item_id
    global recording_palette_index, saved_player_recording_palette_index
    global echo_start_preview, recording_stage_state
    global saved_player_position, saved_player_recording, saved_stage_state
    global saved_player_actor
    global saved_echo_position, saved_echo_stage_state, hold_action_effect
    global game_over_elapsed, stage_entry_target_x
    global echo_team

    game_world.world = [[] for _ in range(6)]
    level_map = StageMap(stage_path(world_number, stage_number))
    sound.observe(level_map, baseline=True)
    camera.zoom = level_map.camera_zoom
    stage_background = StageBackground(
        level_map.pixel_width,
        level_map.pixel_height,
        level_map.background_path,
        tint={1: (195, 207, 222), 2: (190, 204, 194), 3: (146, 162, 178),
              4: (152, 141, 168)}.get(world_number),
    )
    game_world.add_object(stage_background, 0)
    game_world.add_object(level_map, 1)

    if not keep_recording:
        action_recorder.reset()
        recording_item_id = None
        recording_palette_index = 0
    echo_start_preview = None
    active_echo = None
    active_echo_hotkey = None
    recording_echo = None
    recording_hotkey = None
    recording_stage_state = None
    if not preserve_checkpoint:
        saved_player_position = None
        saved_player_recording = None
        saved_player_recording_item_id = None
        saved_player_recording_palette_index = 0
        saved_stage_state = None
        saved_player_actor = None
    saved_echo_position = None
    saved_echo_stage_state = None
    hold_action_effect = None
    game_over_elapsed = 0.0
    hold_key_tracker.reset()
    hotkey_keys_down.clear()

    spawn_x, spawn_y = level_map.player_spawn or (400.0, 64.0)
    player = main_character.MainCharacter(
        x=spawn_x,
        y=spawn_y,
        collision_map=level_map,
    )
    if not preserve_checkpoint:
        saved_player_position = player.capture_position()
        saved_player_recording = action_recorder.snapshot()
        saved_player_recording_item_id = recording_item_id
        saved_player_recording_palette_index = recording_palette_index
        saved_stage_state = level_map.capture_state()
        saved_player_actor = player
    camera.follow(
        player.x,
        player.y + player.DRAW_SIZE * (
            0.5 - player.FRAME_FOOT_OFFSET / player.FRAME_HEIGHT
        ),
        level_map.pixel_width,
        level_map.pixel_height,
    )
    echo_team = (EchoTeam(player, level_map, min(3, world_number-1), FIXED_DT)
                 if world_number >= 3 else None)
    if play_entry:
        view_left = camera.x - camera.width / (2 * camera.zoom)
        player.x = view_left - player.DRAW_SIZE / 2
    stage_entry_target_x = spawn_x
    game_world.add_object(player, 3)
    add_echo_start_preview()


def enter_game_over():
    global game_over_elapsed, screen
    if echo_team:
        echo_team.finish()
    else:
        stop_recording()
    for actor in (player, active_echo):
        if actor is not None:
            actor.pressed_keys.clear()
            actor._pending_command = None
            actor._jump_pressed = False
    hold_key_tracker.reset()
    hotkey_keys_down.clear()
    game_over_elapsed = 0.0
    screen = 'game_over'
    sound.play('fail')


def player_touches_laser():
    check = getattr(level_map, 'touches_lethal_laser', None)
    return player is not None and callable(check) and check(player) is True


def update_world(dt):
    global active_echo
    global world_number, stage_number, game_complete, screen
    global game_over_elapsed

    if screen == 'stage_entry':
        if player.walk_in(dt, stage_entry_target_x):
            screen = 'game'
        level_map.update(dt)
        return
    if screen == 'stage_exit':
        player.walk_out(dt)
        level_map.update(dt)
        screen_x, _ = camera.world_to_screen(player.x, player.y)
        if screen_x - camera.transform_size(player.DRAW_SIZE) / 2 > camera.width:
            following = next_stage(world_number, stage_number)
            if following is None:
                game_complete = True
                sound.play('complete')
                stage_select.show_stages(world_number)
                screen = 'select'
            elif stage_path(*following).is_file():
                world_number, stage_number = following
                reset_world(play_entry=True)
                screen = 'stage_entry'
            else:
                stage_select.show_stages(following[0])
                screen = 'select'
        return
    if screen == 'game_over':
        game_over_elapsed += dt
        if game_over_elapsed >= GAME_OVER_DURATION:
            game_over_elapsed = 0.0
            if echo_team:
                echo_team.restore(death=True)
                camera.follow(player.x, player.y, level_map.pixel_width, level_map.pixel_height)
            else:
                reset_world(keep_recording=True, preserve_checkpoint=True)
            sound.play('resume')
            screen = 'game'
        return
    if screen != 'game':
        return

    recording_finished = False
    if recording_echo is not None:
        command = recording_echo.command_for_tick()
        recording_finished = action_recorder.record(command)

    if echo_team:
        echo_team.tick(dt)
    else:
        game_world.update(dt)
    if recording_finished:
        stop_recording()

    screen_bottom = camera.y - camera.height / (2 * camera.zoom)
    if player is not None and (player.sprite_top() < min(0, screen_bottom) or player_touches_laser()
                               or (echo_team and level_map.factory and level_map.factory.hazardous_to(player))):
        enter_game_over()
        return

    if not echo_team and level_map is not None and player is not None:
        actors = [player]
        if active_echo is not None:
            actors.append(active_echo)
        if recording_echo is not None:
            actors.append(recording_echo)
        level_map.update_mechanisms(actors, dt)
        if player_touches_laser():
            enter_game_over()
            return

    if active_echo is not None and active_echo.finished:
        stop_echo_playback()

    if player is not None and level_map is not None:
        camera_target = (echo_team.pilot if echo_team else recording_echo) or player
        camera.follow(
            camera_target.x,
            camera_target.y + camera_target.DRAW_SIZE * (
                0.5 - camera_target.FRAME_FOOT_OFFSET / camera_target.FRAME_HEIGHT
            ),
            level_map.pixel_width,
            level_map.pixel_height,
        )
        for stage_exit in level_map.stage_exits:
            if echo_team and (echo_team.pilot or (level_map.factory and not level_map.factory.exit_open)):
                continue
            if getattr(level_map, 'sanctum', None) and not level_map.sanctum.exit_open:
                continue
            left, bottom, right, top = stage_exit.rect
            al, ab, ar, at = player.get_collision_box()
            if (not player.grounded or ar <= left or al >= right
                    or at <= bottom or ab >= top):
                continue
            stop_recording()
            player.pressed_keys.clear()
            player._jump_pressed = False
            player._pending_command = None
            hold_key_tracker.reset()
            hotkey_keys_down.clear()
            screen = 'stage_exit'
            progress.finish(world_number, stage_number)
            sound.play('clear')
            break

def render_world():
    global hold_action_effect

    clear_game_canvas()
    if screen == 'settings' and settings_menu.origin == 'title':
        title_screen.draw(background_only=True)
        settings_menu.draw()
        update_canvas()
        return
    if screen == 'title':
        title_screen.draw()
        update_canvas()
        return
    if screen == 'select':
        stage_select.draw()
        update_canvas()
        return
    render_camera = camera
    if screen == 'game_over':
        shake_x, shake_y = game_over_effect.shake_offset(game_over_elapsed)
        render_camera = OffsetCamera(camera, shake_x, shake_y)
    game_world.render(render_camera)
    if stage_select is not None:
        stage_select.draw_stage_number(world_number, stage_number)
    if screen == 'game_over':
        game_over_effect.draw(
            camera.width,
            camera.height,
            game_over_elapsed,
            screen_edge_effect,
        )
        update_canvas()
        return
    if screen == 'pause':
        pause_menu.draw()
        update_canvas()
        return
    if screen == 'settings':
        settings_menu.draw()
        update_canvas()
        return
    if action_recorder.is_recording or (echo_team and echo_team.pilot):
        draw_recording_effect(camera.width, camera.height, screen_edge_effect)
    if hold_action_effect is not None:
        action, started_at = hold_action_effect
        elapsed = time.perf_counter() - started_at
        if elapsed < HOLD_EFFECT_DURATION:
            draw_hold_action_effect(
                camera.width,
                camera.height,
                action,
                elapsed,
                screen_edge_effect,
            )
        else:
            hold_action_effect = None
    if level_map is not None and player is not None:
        if getattr(level_map, 'sanctum', None):
            level_map.sanctum.draw_seal_status()
        if level_map.echo_unlocked:
            if echo_team:
                echo_slot_ui.draw_team(echo_team.slots)
                echo_team.draw_arrows(camera)
            else:
                echo_slot_ui.draw(action_recorder, active_echo, world_number)
        if world_number >= 2 and item_slot_ui is not None:
            controlled = (echo_team.pilot if echo_team else None) or player
            item = level_map.item_system.held_for(controlled)
            if world_number != 3 or item is not None:
                item_slot_ui.draw(item)
    update_canvas()

def main():
    global running, echo_slot_font, echo_slot_ui, item_slot_ui, screen, title_screen, stage_select
    global progress
    global pause_menu, settings_menu, game_over_effect, screen_edge_effect
    running = True
    open_canvas(1280, 720)
    sound.open()
    screen_edge_effect = ScreenEdgeEffect()
    configure_game_window()
    echo_slot_font = load_echo_slot_font()
    echo_slot_ui = EchoSlotUI()
    item_slot_ui = ItemSlotUI()
    progress = StageProgress.load()
    title_screen = TitleScreen(progress)
    stage_select = StageSelect(progress)
    pause_menu = PauseMenu()
    settings_menu = SettingsMenu(sound)
    game_over_effect = GameOverEffect()
    screen = 'title'
    last_frame_time = time.perf_counter()
    accumulator = 0.0
    while running:
        update_window_scale()
        handle_events()
        now = time.perf_counter()
        accumulator = min(accumulator + min(now - last_frame_time, 0.1), 0.1)
        last_frame_time = now
        while screen in ('game', 'game_over', 'stage_exit', 'stage_entry') \
                and accumulator >= FIXED_DT:
            update_world(FIXED_DT)
            accumulator -= FIXED_DT
        if screen not in ('game', 'game_over', 'stage_exit', 'stage_entry'):
            accumulator = 0.0
        music_screen = settings_menu.origin if screen == 'settings' else screen
        sound.mix(music_screen, world_number, camera, action_recorder.is_recording or (echo_team and echo_team.pilot))
        render_world()
        delay(0.01)
    sound.close()
    close_canvas()


if __name__ == '__main__':
    main()
