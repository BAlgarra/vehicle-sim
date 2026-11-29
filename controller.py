"""
controller.py - YOUR CODE GOES HERE.

You have been given three finished pieces:

    Display    opens the window, draws things, reports the keyboard and mouse
    Vehicle    knows how to move when it is given controls
    Autopilot  works out the controls that drive toward a destination

None of them knows the others exist. Right now they are created below but
not connected, so the window is empty and nothing happens.

Your job is to connect them so that the user can drive the vehicle:
  1. by clicking a point in the world, and
  2. by holding the arrow keys or WASD.

Read INTERFACE.md first. It describes what each piece offers.
You may add variables, functions, classes, and extra files as you see fit.

Run this file to start the simulation:  python controller.py
"""

from autopilot import Autopilot
from display import Display
from vehicle import Vehicle

# Pick one: 'car', 'boat', 'drone', or 'submarine'.
VEHICLE_TYPE = "submarine"

WALL_MARGIN = 30.0   # keep the vehicle this far inside the edge (largest vehicle is 27 units wide)
STOP_SPEED = 3.0     # the speed at which braking is finished before calling stop()

X_MIN = WALL_MARGIN
X_MAX = Display.WIDTH - WALL_MARGIN
Y_MIN = WALL_MARGIN
Y_MAX = Display.HEIGHT - WALL_MARGIN

IDLE = "IDLE"
MANUAL = "MANUAL"
AUTOPILOT = "AUTOPILOT"
STOPPING = "BRAKING" 


def clamp_point(x, y):
    """Move a point inside the allowed area (the world minus the margin)."""
    return min(max(x, X_MIN), X_MAX), min(max(y, Y_MIN), Y_MAX)

class Controller:
    def __init__(self, display, vehicle, autopilot):
        self.display = display
        self.vehicle = vehicle
        self.autopilot = autopilot
        self.mode = IDLE

    # ================================== events

    def on_click(self, x, y):
        """Called by the display once per click."""
        if self._keys_held():
            return                                   # manual always wins: ignore the click
        x, y = clamp_point(x, y)                     # a point in the margin could never be reached
        self.autopilot.set_destination(x, y)
        self.display.show_marker(x, y)
        self.mode = AUTOPILOT

    def on_frame(self, dt):
        """Called by the display about 60 times a second."""
        self._update_mode()
        throttle, steering = self._intended_controls()
        vehicle = self.vehicle
        vehicle.set_controls(throttle, steering)     # controls stay set, so we set them every frame
        vehicle.step(dt)
        self._keep_inside_world()
        self.display.draw_vehicle(vehicle.x, vehicle.y, vehicle.heading)
        self._update_status()

    # ================================== input

    def _keys_held(self):
        keys = self.display.keys
        return keys.up or keys.down or keys.left or keys.right

    # ================================== modes

    def _update_mode(self):
        if self._keys_held():
            if self.mode != MANUAL:
                self._forget_trip()                  # driving by hand cancels the trip
            self.mode = MANUAL
        elif self.mode == MANUAL:
            self.mode = IDLE

    def _forget_trip(self):
        self.autopilot.clear_destination()
        self.display.hide_marker()

    # ================================== controls

    def _intended_controls(self):
        if self.mode == MANUAL:
            keys = self.display.keys
            return float(keys.up) - float(keys.down), float(keys.right) - float(keys.left)
        if self.mode == AUTOPILOT:
            return self._autopilot_controls()
        if self.mode == STOPPING:
            return self._braking_controls()
        return 0.0, 0.0                              # IDLE: no input, vehicle coasts

    def _autopilot_controls(self):
        vehicle = self.vehicle
        if self.autopilot.has_arrived(vehicle.x, vehicle.y):
            self._forget_trip()
            self.mode = STOPPING                     # arrived: stop here
            return self._braking_controls()
        return self.autopilot.compute_controls(vehicle.x, vehicle.y, vehicle.heading, vehicle.speed)

    def _braking_controls(self):
        """Brake until nearly stopped, then stop dead (a few units per second is invisible)."""
        speed = self.vehicle.speed
        if abs(speed) <= STOP_SPEED:
            self.vehicle.stop()
            self.mode = IDLE
            return 0.0, 0.0
        return (-1.0 if speed > 0 else 1.0), 0.0

    # ================================== world

    def _keep_inside_world(self):
        """The wall: the vehicle may not leave the allowed area."""
        vehicle = self.vehicle
        x, y = clamp_point(vehicle.x, vehicle.y)
        if x != vehicle.x or y != vehicle.y:
            vehicle.place(x, y)                            # also zeroes the speed

    # ================================== status

    def _update_status(self):
        vehicle = self.vehicle
        text = "%s - %s\nspeed %d" % (VEHICLE_TYPE.upper(), self.mode, round(vehicle.speed))
        if self.autopilot.has_destination():
            text += "   distance %d" % round(self.autopilot.distance_to_destination(vehicle.x, vehicle.y))
        self.display.set_status(text)


def main():
    display = Display(VEHICLE_TYPE)
    vehicle = Vehicle(VEHICLE_TYPE)
    autopilot = Autopilot()
    controller = Controller(display, vehicle, autopilot)
    display.on_click(controller.on_click)
    display.run(controller.on_frame)


if __name__ == "__main__":
    main()