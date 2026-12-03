"""Connects the display, vehicle and autopilot into one simulation.

Controls:
    click           drive to the point and brake to a stop
    shift + click   add the point to the waypoint queue
    arrows / WASD   drive by hand (manual input always wins)
    R               resume a trip paused by driving by hand
    Esc             cancel the trip

Each frame, Controller.on_frame runs these steps in order: read input, pick
the mode, pick the controls, apply wall safety, move the vehicle, clamp it
inside the world, draw it and update the status text.
"""

import math
from collections import deque

from autopilot import Autopilot
from display import Display
from vehicle import Vehicle

# Pick one: 'car', 'boat', 'drone' or 'submarine'.
VEHICLE_TYPE = "submarine"

# Tuning values
WALL_MARGIN = 30.0        # distance kept between the vehicle and the world edge
SAFETY_DECEL = 50.0       # braking rate assumed when planning a stop before a wall
SAFETY_GAIN = 25.0        # speed margin (units/s) that maps to full throttle
SAFETY_BUFFER = 6.0       # aim to stop this far short of the wall
STOP_SPEED = 3.0          # braking is finished below this speed
STALL_SPEED = 3.0         # speed below which the vehicle counts as not moving
BACKOUT_TRIGGER = 14.0    # back off when stopped this close to the wall ahead
BACKOUT_CLEARANCE = 60.0  # keep backing off until this much room is ahead
STUCK_TIMEOUT = 4.0       # seconds without progress before giving up on a trip
NOTICE_SECONDS = 4.0      # seconds a status message stays on screen

# Allowed area for the vehicle: the world minus the margin
X_MIN = WALL_MARGIN
X_MAX = Display.WIDTH - WALL_MARGIN
Y_MIN = WALL_MARGIN
Y_MAX = Display.HEIGHT - WALL_MARGIN


def clamp_point(x, y):
    """Move a point inside the allowed area.

    Args:
        x: Horizontal position.
        y: Vertical position.

    Returns:
        The nearest (x, y) inside the world minus the wall margin.
    """
    return min(max(x, X_MIN), X_MAX), min(max(y, Y_MIN), Y_MAX)


def distance_to_wall(x, y, dx, dy):
    """Find how far a point can travel in a direction before leaving the allowed area.

    Args:
        x: Horizontal position.
        y: Vertical position.
        dx: Horizontal part of the unit direction.
        dy: Vertical part of the unit direction.

    Returns:
        The distance to the nearest wall along the direction, or 0 if already at it.
    """
    nearest = math.inf
    # Distance to the left or right wall, if heading toward one
    if dx > 1e-9:
        nearest = min(nearest, (X_MAX - x) / dx)
    elif dx < -1e-9:
        nearest = min(nearest, (X_MIN - x) / dx)
    # Distance to the top or bottom wall, if heading toward one
    if dy > 1e-9:
        nearest = min(nearest, (Y_MAX - y) / dy)
    elif dy < -1e-9:
        nearest = min(nearest, (Y_MIN - y) / dy)
    return max(nearest, 0.0)


def limit_for_walls(throttle, x, y, heading, speed):
    """Reduce the throttle when the vehicle is too fast to stop before a wall.


    Args:
        throttle: Requested throttle, from -1 to 1.
        x: Horizontal position.
        y: Vertical position.
        heading: Direction the vehicle is pointing, in radians.
        speed: Current speed, negative when reversing.

    Returns:
        A tuple (throttle, braking). braking is True when the throttle was reduced.
    """
    # Find the direction of travel, or the direction about to be travelled
    if abs(speed) > STALL_SPEED:
        sign = 1.0 if speed > 0 else -1.0
    elif throttle > 0:
        sign = 1.0
    elif throttle < 0:
        sign = -1.0
    else:
        return throttle, False

    # Free distance to the wall in that direction
    room = distance_to_wall(x, y, sign * math.cos(heading), sign * math.sin(heading))
    # Fastest speed that still allows a stop: v * v = 2 * a * d
    safe_speed = math.sqrt(2.0 * SAFETY_DECEL * max(room - SAFETY_BUFFER, 0.0))
    # Speed and throttle measured toward the wall
    current = max(speed * sign, 0.0)
    wanted = throttle * sign
    # Cap the throttle so the speed stays under the safe speed
    allowed = min(wanted, (safe_speed - current) / SAFETY_GAIN)
    braking = allowed < wanted - 0.05
    return max(-1.0, min(1.0, allowed * sign)), braking


# Modes
IDLE = "IDLE"
MANUAL = "MANUAL"
AUTOPILOT = "AUTOPILOT"
PAUSED = "PAUSED"        # a trip is remembered but nobody is driving it
STOPPING = "BRAKING"     # braking to a stop after arriving or after Esc


class Controller:
    """Decides what the vehicle does each frame, based on the keys, clicks and current mode."""

    def __init__(self, display, vehicle, autopilot):
        """Set up the controller in the idle state.

        Args:
            display: The Display used for input, drawing and status text.
            vehicle: The Vehicle being driven.
            autopilot: The Autopilot that steers toward a destination.
        """
        self.display = display
        self.vehicle = vehicle
        self.autopilot = autopilot

        self.mode = IDLE
        self.queue = deque()        # waypoints still to visit, current target first
        self.backing_out = False    # autopilot is reversing away from a wall
        self.auto_braking = False   # wall safety reduced the throttle this frame
        self.stuck_time = 0.0       # seconds the autopilot has made no progress
        self.clock = 0.0            # seconds since start, used to time messages
        self.notice = ""            # short message shown to the user
        self.notice_until = 0.0     # clock time when the message disappears
        self._prev_down = {}        # key states from last frame, to spot new presses

    def on_click(self, x, y):
        """Start or extend a trip when the user clicks. Ignored while a key is held.

        Args:
            x: Horizontal position of the click in the window.
            y: Vertical position of the click in the window.
        """
        # Manual input always wins over a click
        if self._keys_held():
            return
        # Force invalid coordinates inside the margin
        point = clamp_point(x, y)
        if self.display.keys.is_down("shift") and self.queue:
            # Shift-click adds a waypoint to the current trip
            self.queue.append(point)
        else:
            # A plain click starts a new trip
            self.queue.clear()
            self.queue.append(point)
            self.mode = AUTOPILOT
            self.backing_out = False
        # Point autopilot and marker coordinates to front of the queue, or clear them if the queue is empty
        self._sync_destination()

    def on_frame(self, dt):
        """Run one frame: choose the controls, move the vehicle, then draw and report.

        Args:
            dt: Seconds since the previous frame.
        """
        self.clock += dt
        # Read the user's input and update the mode
        new_presses = self._read_new_presses()
        self._update_mode(new_presses)
        self._watch_for_stuck(dt)
        # Choose the controls, then let the wall safety limit the throttle
        throttle, steering = self._intended_controls()
        vehicle = self.vehicle
        throttle, self.auto_braking = limit_for_walls(
            throttle, vehicle.x, vehicle.y, vehicle.heading, vehicle.speed)
        # Move the vehicle (controls persist, so they are set every frame)
        vehicle.set_controls(throttle, steering)
        vehicle.step(dt)
        # Keep it inside the world, then show it
        self._keep_inside_world()
        self.display.draw_vehicle(vehicle.x, vehicle.y, vehicle.heading)
        self._update_status()

    def _keys_held(self):
        """Check whether any direction key is held.

        Returns:
            True if an arrow key or WASD key is down.
        """
        keys = self.display.keys
        return keys.up or keys.down or keys.left or keys.right

    def _read_new_presses(self):
        """Detect keys that went down on this frame, rather than being held.

        Returns:
            A dict mapping "r" and "escape" to True on the frame the key goes down.
        """
        new_presses = {}
        for name in ("r", "escape"):
            down = self.display.keys.is_down(name)
            new_presses[name] = down and not self._prev_down.get(name, False)
            self._prev_down[name] = down
        return new_presses

    def _update_mode(self, new_presses):
        """Change the mode based on the keys.

        Args:
            new_presses: New key presses from _read_new_presses.
        """
        # Esc cancels the trip
        if new_presses["escape"]:
            self._cancel_trip()

        # Holding a direction key means manual; letting go pauses any trip
        if self._keys_held():
            self.mode = MANUAL
        elif self.mode == MANUAL:
            self.mode = PAUSED if self.queue else IDLE

        # R resumes a paused trip
        if self.mode == PAUSED and new_presses["r"]:
            self.mode = AUTOPILOT

        # Backing off is only done under autopilot
        if self.mode != AUTOPILOT:
            self.backing_out = False

    def _watch_for_stuck(self, dt):
        """Cancel the trip if the autopilot makes no progress for too long.

        The known case is a vehicle that cannot turn on the spot sitting in a
        corner with a wall close ahead and behind it.

        Args:
            dt: Seconds since the previous frame.
        """
        # Count how long the autopilot has been stationary
        if self.mode == AUTOPILOT and abs(self.vehicle.speed) < STALL_SPEED:
            self.stuck_time += dt
        else:
            self.stuck_time = 0.0
        # Give up and tell the user
        if self.stuck_time > STUCK_TIMEOUT:
            self.stuck_time = 0.0
            self.queue.clear()
            self._sync_destination()
            self.mode = IDLE
            self.notice = "Stuck against the walls - trip cancelled. Drive out by hand."
            self.notice_until = self.clock + NOTICE_SECONDS

    def _cancel_trip(self):
        """Drop the queue and marker, braking to a stop if the autopilot was driving."""
        was = self.mode
        self.queue.clear()
        self._sync_destination()
        if was == AUTOPILOT:
            self.mode = STOPPING
        elif was == PAUSED:
            self.mode = IDLE

    def _sync_destination(self):
        """Point the autopilot and the marker at the front of the queue, or clear them."""
        if self.queue:
            x, y = self.queue[0]
            self.autopilot.set_destination(x, y)
            self.display.show_marker(x, y)
        else:
            self.autopilot.clear_destination()
            self.display.hide_marker()

    def _intended_controls(self):
        """Pick the throttle and steering for the current mode, before wall safety.

        Returns:
            A tuple (throttle, steering), each from -1 to 1.
        """
        if self.mode == MANUAL:
            keys = self.display.keys
            return float(keys.up) - float(keys.down), float(keys.right) - float(keys.left)
        if self.mode == AUTOPILOT:
            return self._autopilot_controls()
        if self.mode == STOPPING:
            return self._braking_controls()
        # IDLE and PAUSED send no input, so the vehicle coasts
        return 0.0, 0.0

    def _autopilot_controls(self):
        """Pick the controls while driving a trip, moving on when a waypoint is reached.

        Returns:
            A tuple (throttle, steering), each from -1 to 1.
        """
        vehicle = self.vehicle
        # Reached the current waypoint: move on to the next one
        if self.autopilot.has_arrived(vehicle.x, vehicle.y):
            self.queue.popleft()
            self._sync_destination()
            if not self.queue:
                # That was the last waypoint, so brake to a stop
                self.mode = STOPPING
                return self._braking_controls()

        # Measure the room ahead and behind
        ahead = distance_to_wall(
            vehicle.x, vehicle.y, math.cos(vehicle.heading), math.sin(vehicle.heading))
        behind = distance_to_wall(
            vehicle.x, vehicle.y, -math.cos(vehicle.heading), -math.sin(vehicle.heading))
        # A vehicle that cannot turn on the spot must reverse away from a wall it faces
        if self.backing_out:
            # Stop once there is room, or when the wall behind blocks the reverse too
            if ahead >= BACKOUT_CLEARANCE or behind < BACKOUT_TRIGGER:
                self.backing_out = False
        elif (ahead < BACKOUT_TRIGGER and behind >= BACKOUT_TRIGGER
              and abs(vehicle.speed) < STALL_SPEED):
            self.backing_out = True
        if self.backing_out:
            return -1.0, 0.0

        # Otherwise let the autopilot steer toward the target
        return self.autopilot.compute_controls(
            vehicle.x, vehicle.y, vehicle.heading, vehicle.speed)

    def _braking_controls(self):
        """Brake until nearly stopped, then stop completely and go idle.

        Returns:
            A tuple (throttle, steering), each from -1 to 1.
        """
        speed = self.vehicle.speed
        # Slow enough: stop completely
        if abs(speed) <= STOP_SPEED:
            self.vehicle.stop()
            self.mode = IDLE
            return 0.0, 0.0
        # Otherwise push against the direction of travel
        return (-1.0 if speed > 0 else 1.0), 0.0

    def _keep_inside_world(self):
        """Put the vehicle back inside the allowed area if it left it (this zeroes its speed)."""
        vehicle = self.vehicle
        clamped_x, clamped_y = clamp_point(vehicle.x, vehicle.y)
        if clamped_x != vehicle.x or clamped_y != vehicle.y:
            vehicle.place(clamped_x, clamped_y)

    def _update_status(self):
        """Write the status text: mode, speed, trip details, warnings and a controls hint."""
        vehicle = self.vehicle
        # First line: vehicle, mode and any wall warnings
        title = "%s - %s" % (VEHICLE_TYPE.upper(), self.mode)
        if self.backing_out:
            title += " (backing off wall)"
        if self.auto_braking:
            title += "   AUTO-BRAKE (wall ahead)"

        # Second line: speed and trip progress
        details = "speed %d" % round(vehicle.speed)
        if self.queue:
            if self.mode == AUTOPILOT:
                details += "   distance %d" % round(
                    self.autopilot.distance_to_destination(vehicle.x, vehicle.y))
                if len(self.queue) > 1:
                    details += "   (+%d queued)" % (len(self.queue) - 1)
            elif self.mode in (MANUAL, PAUSED):
                details += "   trip paused: %d waypoint(s), R to resume" % len(self.queue)

        # Stopped by a wall and unable to turn at zero speed, so say how to get out
        if self.mode == MANUAL and self.auto_braking and abs(vehicle.speed) < STALL_SPEED:
            details += "\nBlocked by the wall - hold S / Down to back away"
        # Temporary message, such as after a trip is cancelled
        if self.clock < self.notice_until:
            details += "\n" + self.notice

        # Last line: controls hint
        hint = "click: go | shift+click: queue | arrows/WASD: drive | R: resume | Esc: cancel"
        self.display.set_status("%s\n%s\n%s" % (title, details, hint))


def main():
    """Create the pieces, connect them and start the display loop."""
    display = Display(VEHICLE_TYPE)
    vehicle = Vehicle(VEHICLE_TYPE)
    autopilot = Autopilot()
    controller = Controller(display, vehicle, autopilot)
    display.on_click(controller.on_click)
    display.run(controller.on_frame)


if __name__ == "__main__":
    main()