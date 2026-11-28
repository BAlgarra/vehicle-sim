"""
vehicle.py - the Vehicle piece.

PROVIDED CODE. Please do not change this file.
You do not need to read it either: everything you need is in INTERFACE.md.

A Vehicle knows how to move. Give it controls, tell it how much time has
passed, and it works out its own new position. It knows nothing about the
window, the keyboard, the mouse, or the autopilot.
"""

import math

VEHICLE_TYPES = ("car", "boat", "drone", "submarine")

# How each vehicle handles. Speeds are in world units per second.
_HANDLING = {
    #             top speed  speeding up  braking  coasting  turning (rad/s)  turns on the spot
    "car":       dict(max_speed=180, accel=160, brake=220, drag=120, turn_rate=2.4, pivots=False),
    "boat":      dict(max_speed=140, accel=70,  brake=60,  drag=30,  turn_rate=1.6, pivots=False),
    "drone":     dict(max_speed=200, accel=260, brake=300, drag=200, turn_rate=3.5, pivots=True),
    "submarine": dict(max_speed=90,  accel=40,  brake=50,  drag=25,  turn_rate=1.1, pivots=False),
}
_REVERSE_FRACTION = 0.4   # top speed in reverse, as a fraction of top speed
_FULL_TURN_SPEED = 12.0   # below this speed a non-pivoting vehicle turns more slowly


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("%s must be a number, but got %r." % (name, value))
    return float(value)


def _approach(value, goal, max_step):
    if value < goal:
        return min(value + max_step, goal)
    return max(value - max_step, goal)


class Vehicle:
    def __init__(self, vehicle_type="car", x=450.0, y=300.0, heading=0.0):
        if vehicle_type not in VEHICLE_TYPES:
            raise ValueError(
                "Unknown vehicle_type %r. Use one of: %s." % (vehicle_type, ", ".join(VEHICLE_TYPES))
            )
        self._type = vehicle_type
        self._handling = _HANDLING[vehicle_type]
        self._x = _number(x, "x")
        self._y = _number(y, "y")
        self._heading = _number(heading, "heading")
        self._speed = 0.0
        self._throttle = 0.0
        self._steering = 0.0

    # ----------------------------------------------------- read-only state

    @property
    def vehicle_type(self):
        return self._type

    @property
    def x(self):
        return self._x

    @property
    def y(self):
        return self._y

    @property
    def heading(self):
        return self._heading

    @property
    def speed(self):
        return self._speed

    def __setattr__(self, name, value):
        if name in ("x", "y", "heading", "speed", "vehicle_type"):
            raise AttributeError(
                "vehicle.%s is read-only. Move the vehicle with set_controls() and step(), "
                "or reposition it with place()." % name
            )
        object.__setattr__(self, name, value)

    # ------------------------------------------------------------ commands

    def set_controls(self, throttle, steering):
        """Set the controls. They stay set until you change them.

        throttle: -1.0 (full reverse) to 1.0 (full ahead). 0 lets it coast to a stop.
        steering: -1.0 (full left) to 1.0 (full right). 0 is straight ahead.
        Values outside that range are limited to it.
        """
        self._throttle = max(-1.0, min(1.0, _number(throttle, "throttle")))
        self._steering = max(-1.0, min(1.0, _number(steering, "steering")))

    def step(self, dt):
        """Move the vehicle forward in time by dt seconds, using the current controls."""
        dt = _number(dt, "dt")
        if dt < 0:
            raise ValueError("dt must not be negative, but got %r." % dt)
        handling = self._handling

        # Speed
        if self._throttle == 0:
            self._speed = _approach(self._speed, 0.0, handling["drag"] * dt)
        else:
            top = handling["max_speed"] * (1.0 if self._throttle > 0 else _REVERSE_FRACTION)
            goal = self._throttle * top
            slowing = abs(goal) < abs(self._speed) or goal * self._speed < 0
            rate = handling["brake"] if slowing else handling["accel"]
            self._speed = _approach(self._speed, goal, rate * dt)

        # Heading. Most vehicles only turn while moving, and steer the
        # other way when reversing.
        if handling["pivots"]:
            turn_factor = 1.0
        else:
            turn_factor = max(-1.0, min(1.0, self._speed / _FULL_TURN_SPEED))
        self._heading += handling["turn_rate"] * self._steering * turn_factor * dt

        # Position
        self._x += math.cos(self._heading) * self._speed * dt
        self._y += math.sin(self._heading) * self._speed * dt

    def stop(self):
        """Stop dead: speed and controls all go to zero."""
        self._speed = 0.0
        self._throttle = 0.0
        self._steering = 0.0

    def place(self, x, y, heading=None):
        """Put the vehicle somewhere else and stop it. heading is kept if not given."""
        self._x = _number(x, "x")
        self._y = _number(y, "y")
        if heading is not None:
            self._heading = _number(heading, "heading")
        self.stop()
