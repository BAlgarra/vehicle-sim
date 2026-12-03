"""
Test helpers: a stand-in Display and a small simulator around the real Controller.

The real Display opens a window, which tests do not want. Instead we put a
fake `display` module in place before controller.py is imported. The real
Vehicle and Autopilot are used unchanged, so what the tests exercise is the
actual connection logic in controller.py.
"""

import math
import os
import sys
import types

# Make the project folder importable (this file lives in tests/).
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class FakeKeys:
    """Same names as the real display.keys. Add names to `held` to press keys."""

    def __init__(self):
        self.held = set()

    up = property(lambda self: bool(self.held & {"up", "w"}))
    down = property(lambda self: bool(self.held & {"down", "s"}))
    left = property(lambda self: bool(self.held & {"left", "a"}))
    right = property(lambda self: bool(self.held & {"right", "d"}))

    def is_down(self, name):
        return name in self.held


class FakeDisplay:
    WIDTH = 900
    HEIGHT = 600

    def __init__(self, vehicle_type="car"):
        self.keys = FakeKeys()
        self.marker = None
        self.status = ""
        self.pose = None

    def show_marker(self, x, y):
        self.marker = (x, y)

    def hide_marker(self):
        self.marker = None

    def set_status(self, text):
        self.status = text

    def draw_vehicle(self, x, y, heading):
        self.pose = (x, y, heading)

    def on_click(self, function):
        pass

    def run(self, on_frame=None):
        pass


_fake_module = types.ModuleType("display")
_fake_module.Display = FakeDisplay
sys.modules["display"] = _fake_module

import controller  # noqa: E402  (must come after the fake display is installed)
from autopilot import Autopilot  # noqa: E402
from vehicle import Vehicle  # noqa: E402

VEHICLE_TYPES = ("car", "boat", "drone", "submarine")
FRAME = 1.0 / 60.0


class Sim:
    """A controller wired to the real Vehicle and Autopilot, stepped by hand."""

    def __init__(self, vehicle_type, x=450.0, y=300.0, heading=0.0):
        controller.VEHICLE_TYPE = vehicle_type
        self.display = FakeDisplay(vehicle_type)
        self.vehicle = Vehicle(vehicle_type, x, y, heading)
        self.autopilot = Autopilot()
        self.controller = controller.Controller(self.display, self.vehicle, self.autopilot)
        self.time = 0.0
        self.left_world = False     # True if the vehicle was ever outside the allowed area
        self.clamp_hits = 0         # how often the hard wall had to push the vehicle back

        real_place = self.vehicle.place

        def counting_place(*args, **kwargs):
            self.clamp_hits += 1
            return real_place(*args, **kwargs)

        self.vehicle.place = counting_place

    # ---- time

    def step(self):
        self.controller.on_frame(FRAME)
        self.time += FRAME
        v = self.vehicle
        inside = (controller.X_MIN - 1e-6 <= v.x <= controller.X_MAX + 1e-6 and
                  controller.Y_MIN - 1e-6 <= v.y <= controller.Y_MAX + 1e-6)
        if not inside:
            self.left_world = True

    def run(self, seconds):
        for _ in range(int(seconds / FRAME)):
            self.step()

    def run_until(self, condition, limit=60.0):
        """Step until condition() is true. Returns True, or False if `limit` seconds pass."""
        for _ in range(int(limit / FRAME)):
            self.step()
            if condition():
                return True
        return False

    def run_trip(self, limit=120.0):
        """Run until the controller is idle again."""
        return self.run_until(lambda: self.controller.mode == controller.IDLE, limit)

    # ---- user actions

    def click(self, x, y, shift=False):
        if shift:
            self.display.keys.held.add("shift")
        self.controller.on_click(x, y)
        self.display.keys.held.discard("shift")

    def hold(self, *names):
        self.display.keys.held |= set(names)

    def release(self, *names):
        self.display.keys.held -= set(names)

    def tap(self, name, frames=3):
        self.hold(name)
        self.run(frames * FRAME)
        self.release(name)
        self.step()

    def press_once(self, name):
        """A key press lasting one frame (for R and Esc)."""
        self.hold(name)
        self.step()
        self.release(name)

    # ---- measurements

    def distance_to(self, x, y):
        return math.hypot(self.vehicle.x - x, self.vehicle.y - y)
