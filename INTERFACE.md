# Public interface

There are three pieces. Each lives in its own file and does one job.

| Piece | File | Its job |
| --- | --- | --- |
| `Display` | `display.py` | Opens the window, draws things, reports the keyboard and mouse. |
| `Vehicle` | `vehicle.py` | Knows how to move when it is given controls. |
| `Autopilot` | `autopilot.py` | Works out the controls that drive toward a destination. |

**None of the pieces knows the others exist.** The display does not know where
the vehicle is until you tell it. The vehicle does not know about keys or
clicks. The autopilot never touches the vehicle. Your code carries information
from one piece to the next.

You do not need any math beyond adding and subtracting. The pieces do the rest.

## Things all three pieces agree on

- The world is 900 wide and 600 tall: `Display.WIDTH` and `Display.HEIGHT`.
- `(0, 0)` is the **top-left** corner. `x` grows to the right, `y` grows
  **downward**. Grid lines are 50 units apart.
- `heading` is an angle in radians. `0` faces right. You never need to
  calculate one: pass headings from one piece to another as they are.
- `throttle` and `steering` are numbers from `-1.0` to `1.0`.
  - `throttle`: `1.0` is full ahead, `-1.0` is full reverse, `0` is no power.
  - `steering`: `1.0` is full right, `-1.0` is full left, `0` is straight.
- `dt` is a length of time in seconds.

## Display

```python
display = Display(vehicle_type)
```

`vehicle_type` chooses the picture: `'car'`, `'boat'`, `'drone'`, or
`'submarine'`.

| Call | What it does |
| --- | --- |
| `display.run(on_frame)` | Opens the window and calls your `on_frame(dt)` function about 60 times per second. It does not return until the window is closed, so call it last. |
| `display.draw_vehicle(x, y, heading)` | Draws the vehicle picture there. The picture stays where it is until you call this again. |
| `display.on_click(function)` | Registers your function. From then on, `function(x, y)` is called once each time the user clicks in the world, with the clicked point. |
| `display.keys.up` | `True` while the user holds the Up arrow or W. |
| `display.keys.down` | `True` while the user holds the Down arrow or S. |
| `display.keys.left` | `True` while the user holds the Left arrow or A. |
| `display.keys.right` | `True` while the user holds the Right arrow or D. |
| `display.keys.is_down(name)` | `True` while the named key is held. Works for any key. Letters and digits are themselves: `is_down('r')`. Others include `'space'`, `'shift'`, `'ctrl'`, `'enter'`, `'escape'`. |
| `display.show_marker(x, y)` | Draws a red target marker. Calling it again moves the marker. |
| `display.hide_marker()` | Removes the marker. |
| `display.set_status(text)` | Shows text in the top-left corner. Use `\n` for more lines, `''` to clear. |
| `display.clear_trail()` | Erases the dotted trail behind the vehicle. |

`dt` is usually about `0.016` and is never more than `0.05`.

## Vehicle

```python
vehicle = Vehicle(vehicle_type)
```

`vehicle_type` chooses how it handles. The four types accelerate, brake, and
turn differently. Only the drone can turn on the spot. The vehicle starts in
the middle of the world, facing right, standing still.

| Call | What it does |
| --- | --- |
| `vehicle.set_controls(throttle, steering)` | Sets the controls. They stay set until you change them. |
| `vehicle.step(dt)` | Moves the vehicle forward in time by `dt` seconds using the current controls. Nothing moves unless you call this. |
| `vehicle.x`, `vehicle.y` | Where it is now. Read-only. |
| `vehicle.heading` | Which way it faces now. Read-only. |
| `vehicle.speed` | How fast it is going now, in units per second. Negative in reverse. Read-only. |
| `vehicle.stop()` | Stops it dead. Speed and controls go to zero. |
| `vehicle.place(x, y)` | Puts it somewhere else and stops it. `vehicle.place(x, y, heading)` also turns it. |

The vehicle has no idea where the edge of the world is. If you drive it past
the edge it keeps going. What should happen there is your decision.

## Autopilot

```python
autopilot = Autopilot()
```

| Call | What it does |
| --- | --- |
| `autopilot.set_destination(x, y)` | Sets where to go. Replaces any earlier destination. |
| `autopilot.has_destination()` | `True` if a destination is set. |
| `autopilot.clear_destination()` | Forgets the destination. |
| `autopilot.compute_controls(x, y, heading, speed)` | Give it where the vehicle is and how it is moving now. Returns `(throttle, steering)`: the controls that drive toward the destination. |
| `autopilot.has_arrived(x, y)` | `True` if that point is close enough to the destination to count as there. |
| `autopilot.distance_to_destination(x, y)` | How far that point is from the destination. |
| `autopilot.destination` | The destination as `(x, y)`, or `None`. |

`compute_controls`, `has_arrived`, and `distance_to_destination` need a
destination. Calling them without one is an error.

The autopilot only gives advice. It does not move anything, and it does not
clear its own destination on arrival.

## When something goes wrong

- If your code raises an exception, a red bar at the bottom of the world shows
  the message, and the full traceback is printed in the terminal. The window
  stays open.
- If you pass a piece something that is not a number, it raises an exception
  that names the argument.

## Example

This shows the shape of the code for one piece. It draws the vehicle and
reports clicks, and connects nothing else.

```python
from display import Display

display = Display('drone')


def clicked(x, y):
    display.set_status('you clicked %d, %d' % (x, y))


def on_frame(dt):
    display.draw_vehicle(450, 300, 0)


display.on_click(clicked)
display.run(on_frame)
```
