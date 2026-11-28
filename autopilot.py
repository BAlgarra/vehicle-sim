"""
autopilot.py - the Autopilot piece.

PROVIDED CODE. Please do not change this file.
You do not need to read it either: everything you need is in INTERFACE.md.

An Autopilot knows how to steer toward a destination. Tell it where the
vehicle is, and it answers with the controls to use. It never touches the
vehicle itself, and it knows nothing about the window, keyboard, or mouse.
"""

import math

_ARRIVAL_RADIUS = 14.0    # this close to the destination counts as arrived
_CRUISE_SPEED = 250.0     # never asks for more than this
_GENTLE_BRAKING = 40.0    # plans to slow down no harder than this
_CREEP_SPEED = 12.0       # keeps moving at least this fast so it can still turn
_SPEED_GAIN = 25.0
_STEERING_GAIN = 2.0


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("%s must be a number, but got %r." % (name, value))
    return float(value)


class Autopilot:
    def __init__(self):
        self._destination = None

    @property
    def destination(self):
        """The current destination as (x, y), or None if there is none."""
        return self._destination

    def has_destination(self):
        """True if a destination is set."""
        return self._destination is not None

    def set_destination(self, x, y):
        """Set where to go. Replaces any earlier destination."""
        self._destination = (_number(x, "x"), _number(y, "y"))

    def clear_destination(self):
        """Forget the destination."""
        self._destination = None

    def _require_destination(self, method):
        if self._destination is None:
            raise RuntimeError(
                "autopilot.%s() was called but no destination is set. "
                "Call set_destination() first, or check has_destination()." % method
            )

    def distance_to_destination(self, x, y):
        """How far the point (x, y) is from the destination."""
        self._require_destination("distance_to_destination")
        return math.hypot(self._destination[0] - _number(x, "x"),
                          self._destination[1] - _number(y, "y"))

    def has_arrived(self, x, y):
        """True if the point (x, y) is close enough to the destination to count as there."""
        self._require_destination("has_arrived")
        return self.distance_to_destination(x, y) <= _ARRIVAL_RADIUS

    def compute_controls(self, x, y, heading, speed):
        """Work out the controls that drive a vehicle toward the destination.

        x, y, heading, speed: where the vehicle is and how it is moving now.
        Returns (throttle, steering), each between -1.0 and 1.0.
        """
        self._require_destination("compute_controls")
        x = _number(x, "x")
        y = _number(y, "y")
        heading = _number(heading, "heading")
        speed = _number(speed, "speed")

        dx = self._destination[0] - x
        dy = self._destination[1] - y
        distance = math.hypot(dx, dy)

        error = math.atan2(dy, dx) - heading
        error = math.atan2(math.sin(error), math.cos(error))     # between -pi and pi

        steering = max(-1.0, min(1.0, _STEERING_GAIN * error))

        # Slow down near the destination, and when pointing the wrong way.
        wanted = min(_CRUISE_SPEED, math.sqrt(2.0 * _GENTLE_BRAKING * distance))
        wanted *= max(0.0, math.cos(error))
        wanted = max(wanted, _CREEP_SPEED)
        throttle = max(-1.0, min(1.0, (wanted - speed) / _SPEED_GAIN))

        return throttle, steering
