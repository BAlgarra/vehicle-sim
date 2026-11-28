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
VEHICLE_TYPE = "car"

display = Display(VEHICLE_TYPE)
vehicle = Vehicle(VEHICLE_TYPE)
autopilot = Autopilot()


def on_frame(dt):
    """Called about 60 times per second. dt is the seconds since the last call."""
    # TODO: connect the pieces.
    pass


display.run(on_frame)
