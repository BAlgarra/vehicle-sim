# Vehicle simulation: starter kit

## Run it

You need Python 3.8 or newer. There is nothing to `pip install`. Some systems
need a one-time setup first: see the table below.

```
python controller.py
```

On some computers the command is `python3 controller.py`.

A window opens with an empty grid. Nothing is drawn yet, because the pieces
are not connected. After you edit a file, close the window and run the
command again.

If the window opens behind your terminal, or the keys do nothing, click the
window once.

If the program stops with a message instead of opening a window, the message
tells you what to install or change for your system. The usual cases:

| System | What to know |
| --- | --- |
| Windows | Use Python from python.org or the Microsoft Store, and run it from PowerShell or Command Prompt. |
| macOS | The Python that comes with macOS cannot draw the window. Use Python from python.org or Homebrew. |
| WSL | Needs `sudo apt install python3-tk` and a WSL that can show windows (Windows 11, or Windows 10 after `wsl --update`). Running with Python for Windows from PowerShell also works. |
| Linux | Needs your distribution's tkinter package, for example `sudo apt install python3-tk`. |

## Files

| File | What it is | Edit it? |
| --- | --- | --- |
| `controller.py` | Where your code goes. | Yes |
| `INTERFACE.md` | Describes what each piece offers. Read this first. | No |
| `display.py` | The Display piece: window, keyboard, mouse. | No |
| `vehicle.py` | The Vehicle piece: movement. | No |
| `autopilot.py` | The Autopilot piece: steering toward a destination. | No |

If you think one of the pieces needs a change to do what you want, do not
change it. Tell us what you would change, and why, in your notes.

## Your notes

Replace this section with your answers before you submit.

- Which vehicle did you choose, and why?
I chose the submarine. It has the lowest braking rate and slowest turn rate out of the four vehicles, so it is the slowest to brake and turn. The added safety features take this into account, so it is conservative for the other three vehicles and should work for them with little change. It also seemed the most relevant to SeeByte.

- What happens when the user presses a key while the vehicle is on its way to a clicked point?
Pressing an arrow or WASD key switches to manual control, and clicks are ignored while a key is held. This pauses the current navigation, keeping the destination marker visible and coordinates in queue until the user resumes autopilot by pressing "r", or cancels the trip by pressing "esc".

- What happens when the vehicle arrives at a clicked point?
The current waypoint is first removed from the queue. 
If destination queue is now empty, autopilot is complete, the vehicle coasts to a stop, and we remove the destination marker from display.
If the destination queue still contains more stops, we set the display marker and autopilot to the next coordinates in queue, continuing the trip.

- What happens at the edge of the world?
At the edge of the world the vehicle is forcefully kept in bounds with a few checks. A click outside the allowed area is moved to the nearest valid coordinates before being passed to the autopilot. During manual input, we keep track of how far it would take the vehicle to stop at any given time, and reduce the throttle if a wall is detected within that distance. Lastly, a vehicle outside of the allowed area is placed back inside and its speed set to zero as a last resort.

- Known problems:
We currently only check for how far it would take the vehicle to stop going in a straight line, but it is possible to drive parallel to an edge, build up speed, then turn into the wall before the current safety check would be able to stop in time, and the hard clamp stops it abruptly instead. An idea was to check in a radius around the vehicle at all times, not just a ray in front, but this would slow the vehicle when travelling parallel to a wall. Another possibility was to prevent the user from steering toward the closest wall when within a safety threshold. 
A non-pivoting vehicle pressed into a wall at an angle can stall, since it can't turn at zero speed. Currently the user is updated via the display and instructed to manually reverse out.


- What you would do next with more time:
With more time, I would like to include a more robust safety feature for manual driving using either the radius check or steering blocking idea mentioned above. When arriving at a destination in a queue, having a toggle to pause before continuing to the next waypoint could be useful. I would also add the ability to toggle multiple safety settings, such as the forcefully reducing the throttle when headed toward a wall, to improve the driving experience at the cost of potential risk driving out of bounds if desired. A change to Display.py to display multiple navigation markers at once, perhaps numbered in order, would help show the planned route when multiple destinations are set.

- Resources you used (documentation, tutorials, AI tools, anything else):
Starter .zip - INTERFACE.md and all .py files for reference.
Claude - Generating Google-style docstrings, tests, formatting, implementing some logic.

