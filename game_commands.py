from dataclasses import dataclass


@dataclass(frozen=True)
class PlayerCommand:
    move_x: int = 0
    jump_pressed: bool = False
    interact_held: bool = False
    item_drop_pressed: bool = False
    item_use_pressed: bool = False
    aim_y: int = 0
    interact_pressed: bool = False
    winch_pressed: bool = False


@dataclass(frozen=True)
class ActorPose:
    x: float
    y: float
    facing_left: bool
    velocity_y: float
    grounded: bool
    wind_velocity_x: float = 0.0
    crane_name: str | None = None
