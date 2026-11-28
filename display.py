"""
display.py - the Display piece.

PROVIDED CODE. Please do not change this file.
You do not need to read it either: everything you need is in INTERFACE.md.

A Display owns the window. It draws what you tell it to draw, and it tells
you what the user is doing with the keyboard and mouse. It knows nothing
about the vehicle or the autopilot: it only draws a picture where you say.
"""

import math
import sys
import time
import traceback

_PYTHON_VERSION = "%d.%d" % sys.version_info[:2]

try:
    import tkinter as tk
except ImportError:
    sys.exit(
        "This simulation needs tkinter, which normally comes with Python.\n"
        "  Windows / python.org installer: re-run the installer and tick 'tcl/tk and IDLE'.\n"
        "  macOS with Homebrew:            brew install python-tk@%s\n"
        "  Ubuntu / Debian / WSL:          sudo apt install python3-tk\n"
        "  Fedora:                         sudo dnf install python3-tkinter" % _PYTHON_VERSION
    )

if sys.platform == "darwin" and tk.TkVersion < 8.6:
    sys.exit(
        "This Python (%s) uses the old Tk %s that comes with macOS.\n"
        "On current macOS it opens a blank white window, so the simulation cannot run with it.\n"
        "Use a Python that has Tk 8.6 or newer. Either of these works:\n"
        "  python.org:  install Python from https://www.python.org/downloads/ then open a\n"
        "               new terminal and run this again.\n"
        "  Homebrew:    brew install python python-tk\n"
        "               then run:  $(brew --prefix)/bin/python3 controller.py"
        % (sys.executable, tk.TkVersion)
    )

_NO_WINDOW_HELP = (
    "Could not open a window: %s\n"
    "Python is running somewhere that has no screen to draw on.\n"
    "  WSL:     in Windows PowerShell run 'wsl --update' then 'wsl --shutdown', and try again.\n"
    "           Or use Python for Windows instead: in PowerShell, in this folder, run\n"
    "           'python controller.py'.\n"
    "  SSH or a container: run it on your own computer instead."
)

VEHICLE_TYPES = ("car", "boat", "drone", "submarine")

_MAX_DT = 0.05            # seconds; longer frames are shortened to this
_FRAME_MS = 16            # about 60 frames per second
_KEY_RELEASE_MS = 20      # see Display._on_key_release
_TRAIL_POINTS = 400
_TRAIL_BREAK = 120        # a jump longer than this starts a new trail
_FRAME_TAG = "frame"
_FONT = ("Courier", 11)

_BACKGROUNDS = {"car": "#e9e6df", "boat": "#d6e8f2", "drone": "#e4eedd", "submarine": "#c9dbe8"}
_GRID_COLOURS = {"car": "#dbd8d1", "boat": "#c8dae4", "drone": "#d6e0cf", "submarine": "#bccdda"}

# Arrow keys and WASD both feed the same four direction flags.
_DIRECTION_KEYS = {
    "up": ("up", "w"),
    "down": ("down", "s"),
    "left": ("left", "a"),
    "right": ("right", "d"),
}
_KEY_ALIASES = {
    "shift_l": "shift", "shift_r": "shift",
    "control_l": "ctrl", "control_r": "ctrl",
    "alt_l": "alt", "alt_r": "alt",
    "return": "enter", "kp_enter": "enter",
}


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("%s must be a number, but got %r." % (name, value))
    return float(value)


class Keys:
    """Which keys are held right now."""

    def __init__(self):
        self.up = False
        self.down = False
        self.left = False
        self.right = False
        self._held = set()

    def is_down(self, name):
        """True while the named key is held, e.g. is_down('r') or is_down('space')."""
        return str(name).lower() in self._held

    def _refresh(self):
        for direction, names in _DIRECTION_KEYS.items():
            setattr(self, direction, any(name in self._held for name in names))


class Display:
    WIDTH = 900
    HEIGHT = 600

    def __init__(self, vehicle_type="car"):
        if vehicle_type not in VEHICLE_TYPES:
            raise ValueError(
                "Unknown vehicle_type %r. Use one of: %s." % (vehicle_type, ", ".join(VEHICLE_TYPES))
            )
        self.keys = Keys()
        self._vehicle_type = vehicle_type
        self._on_click = None
        self._on_frame = None
        self._pose = None           # (x, y, heading) of the picture, once drawn
        self._marker = None
        self._status = ""
        self._error = ""
        self._trail = []
        self._root = None
        self._canvas = None
        self._last_time = None
        self._pending_releases = {}

    # --------------------------------------------------------------- public

    def on_click(self, function):
        """Ask to be told about mouse clicks. function(x, y) is called once per click."""
        if not callable(function):
            raise TypeError("display.on_click() needs a function.")
        self._on_click = function

    def draw_vehicle(self, x, y, heading):
        """Draw the vehicle picture at (x, y), facing heading. Call it whenever the vehicle moves."""
        self._pose = (_number(x, "x"), _number(y, "y"), _number(heading, "heading"))

    def show_marker(self, x, y):
        """Draw a red target marker at (x, y). Calling it again moves the marker."""
        self._marker = (_number(x, "x"), _number(y, "y"))

    def hide_marker(self):
        """Remove the target marker."""
        self._marker = None

    def set_status(self, text):
        """Show text in the top-left corner. Use '\\n' for more than one line."""
        self._status = "" if text is None else str(text)

    def clear_trail(self):
        """Erase the dotted trail behind the vehicle."""
        self._trail = []

    def run(self, on_frame=None):
        """Open the window. Calls on_frame(dt) about 60 times per second until the window is closed."""
        if self._root is not None:
            raise RuntimeError("display.run() was called twice. Call it once.")
        if on_frame is not None and not callable(on_frame):
            raise TypeError("display.run() needs a function.")
        self._on_frame = on_frame

        try:
            root = tk.Tk()
        except tk.TclError as error:
            sys.exit(_NO_WINDOW_HELP % error)
        root.title("Vehicle Simulation")
        root.resizable(False, False)
        canvas = tk.Canvas(
            root, width=self.WIDTH, height=self.HEIGHT,
            background=_BACKGROUNDS[self._vehicle_type], highlightthickness=0, cursor="crosshair",
        )
        canvas.pack()
        self._root = root
        self._canvas = canvas
        self._draw_grid()

        root.bind("<KeyPress>", self._on_key_press)
        root.bind("<KeyRelease>", self._on_key_release)
        root.bind("<FocusOut>", self._release_all_keys)
        canvas.bind("<Button-1>", self._on_mouse_click)

        root.after(0, self._frame)
        root.lift()
        root.focus_force()
        root.mainloop()

    # ---------------------------------------------------------------- input

    @staticmethod
    def _key_name(event):
        name = event.keysym.lower()
        return _KEY_ALIASES.get(name, name)

    def _on_key_press(self, event):
        name = self._key_name(event)
        pending = self._pending_releases.pop(name, None)
        if pending is not None:
            self._root.after_cancel(pending)
        self.keys._held.add(name)
        self.keys._refresh()

    def _on_key_release(self, event):
        # On Linux a held key sends release+press pairs many times per second.
        # Waiting a moment before believing a release hides that from your code.
        name = self._key_name(event)
        if name in self._pending_releases:
            return

        def release():
            self._pending_releases.pop(name, None)
            self.keys._held.discard(name)
            self.keys._refresh()

        self._pending_releases[name] = self._root.after(_KEY_RELEASE_MS, release)

    def _release_all_keys(self, event=None):
        for pending in self._pending_releases.values():
            self._root.after_cancel(pending)
        self._pending_releases.clear()
        self.keys._held.clear()
        self.keys._refresh()

    def _on_mouse_click(self, event):
        if self._on_click is not None:
            self._run_user_code(self._on_click, float(event.x), float(event.y))

    # ----------------------------------------------------------------- loop

    def _frame(self):
        now = time.perf_counter()
        dt = 0.0 if self._last_time is None else min(now - self._last_time, _MAX_DT)
        self._last_time = now
        try:
            if self._on_frame is not None and dt > 0:
                self._run_user_code(self._on_frame, dt)
            self._record_trail()
            self._draw()
        finally:
            self._root.after(_FRAME_MS, self._frame)

    def _run_user_code(self, function, *args):
        try:
            function(*args)
            self._error = ""
        except Exception as error:  # show the problem instead of closing the window
            message = "Error in your code: %s: %s" % (type(error).__name__, error)
            if message != self._error:
                traceback.print_exc()
            self._error = message

    def _record_trail(self):
        if self._pose is None:
            return
        x, y = self._pose[0], self._pose[1]
        if not self._trail:
            self._trail.append((x, y))
            return
        distance = math.hypot(x - self._trail[-1][0], y - self._trail[-1][1])
        if distance > _TRAIL_BREAK:
            self._trail = [(x, y)]
        elif distance > 3:
            self._trail.append((x, y))
            if len(self._trail) > _TRAIL_POINTS:
                del self._trail[0]

    # -------------------------------------------------------------- drawing

    def _draw_grid(self):
        colour = _GRID_COLOURS[self._vehicle_type]
        for x in range(50, self.WIDTH, 50):
            self._canvas.create_line(x, 0, x, self.HEIGHT, fill=colour)
        for y in range(50, self.HEIGHT, 50):
            self._canvas.create_line(0, y, self.WIDTH, y, fill=colour)

    def _draw(self):
        canvas = self._canvas
        canvas.delete(_FRAME_TAG)
        if self._pose is None:
            canvas.create_text(
                self.WIDTH / 2, self.HEIGHT / 2, font=_FONT, fill="#52606d", tags=_FRAME_TAG,
                text="Nothing has been drawn yet.\nCall display.draw_vehicle(x, y, heading) to show the vehicle.",
                justify="center",
            )
        else:
            self._draw_trail()
        if self._marker is not None:
            self._draw_marker()
        if self._pose is not None:
            _VEHICLE_DRAWERS[self._vehicle_type](self)
        self._draw_status()
        self._draw_error()

    def _draw_trail(self):
        points = list(self._trail) + [(self._pose[0], self._pose[1])]
        if len(points) < 2:
            return
        flat = [coordinate for point in points for coordinate in point]
        self._canvas.create_line(*flat, fill="#8a9bb0", width=2, dash=(4, 6), tags=_FRAME_TAG)

    def _draw_marker(self):
        x, y = self._marker
        red = "#c0392b"
        self._canvas.create_oval(x - 10, y - 10, x + 10, y + 10, outline=red, width=2, tags=_FRAME_TAG)
        self._canvas.create_line(x - 16, y, x + 16, y, fill=red, width=2, tags=_FRAME_TAG)
        self._canvas.create_line(x, y - 16, x, y + 16, fill=red, width=2, tags=_FRAME_TAG)

    def _to_world(self, points):
        """Rotate and move points from picture coordinates to world coordinates."""
        x, y, heading = self._pose
        cos_h = math.cos(heading)
        sin_h = math.sin(heading)
        flat = []
        for px, py in points:
            flat.append(x + px * cos_h - py * sin_h)
            flat.append(y + px * sin_h + py * cos_h)
        return flat

    def _polygon(self, points, fill, outline="", width=1):
        self._canvas.create_polygon(*self._to_world(points), fill=fill, outline=outline,
                                    width=width, tags=_FRAME_TAG)

    def _circle(self, centre, radius, fill):
        x, y = self._to_world([centre])
        self._canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                                 fill=fill, outline="", tags=_FRAME_TAG)

    def _draw_status(self):
        if not self._status:
            return
        canvas = self._canvas
        text = canvas.create_text(20, 17, text=self._status, anchor="nw", font=_FONT,
                                  fill="#1f2933", tags=_FRAME_TAG)
        left, top, right, bottom = canvas.bbox(text)
        box = canvas.create_rectangle(left - 10, top - 7, right + 10, bottom + 7,
                                      fill="#fbfcfd", outline="", tags=_FRAME_TAG)
        canvas.tag_lower(box, text)

    def _draw_error(self):
        if not self._error:
            return
        self._canvas.create_rectangle(0, self.HEIGHT - 34, self.WIDTH, self.HEIGHT,
                                      fill="#c0392b", outline="", tags=_FRAME_TAG)
        self._canvas.create_text(12, self.HEIGHT - 17, text=self._error, anchor="w", font=_FONT,
                                 fill="#ffffff", width=self.WIDTH - 24, tags=_FRAME_TAG)


def _rect(x, y, width, height):
    return [(x, y), (x + width, y), (x + width, y + height), (x, y + height)]


# Every picture is drawn pointing right (+x), centred on (0, 0).

def _draw_car(display):
    for wheel_x, wheel_y in ((-12, -13), (-12, 9), (8, -13), (8, 9)):
        display._polygon(_rect(wheel_x, wheel_y, 9, 4), "#1f2933")
    body = [(-16, -10), (16, -10), (20, -6), (20, 6), (16, 10), (-16, 10), (-20, 6), (-20, -6)]
    display._polygon(body, "#c0392b")
    display._polygon(_rect(4, -7, 7, 14), "#f4f6f8")              # windscreen, at the front


def _draw_boat(display):
    hull = [(24, 0), (18, -5), (10, -8.5), (0, -10), (-20, -10),
            (-20, 10), (0, 10), (10, 8.5), (18, 5)]                # bow at the front
    display._polygon(hull, "#f4f6f8", outline="#1f2933", width=2)
    display._polygon(_rect(-12, -5, 14, 10), "#d98324")           # cabin


def _draw_drone(display):
    rotors = ((-14, -14), (14, 14), (-14, 14), (14, -14))
    for rotor in rotors:
        display._circle(rotor, 8, "#b3bfae")
    for start_point, end_point in ((rotors[0], rotors[1]), (rotors[2], rotors[3])):
        display._canvas.create_line(*display._to_world([start_point, end_point]),
                                    fill="#1f2933", width=3, tags=_FRAME_TAG)
    display._polygon(_rect(-7, -6, 14, 12), "#2d6a4f")
    display._polygon([(14, 0), (7, -4), (7, 4)], "#c0392b")        # nose arrow, at the front


def _draw_submarine(display):
    display._polygon(_rect(-27, -8, 4, 16), "#1f2933")            # tail fins, at the back
    hull = [(24 * math.cos(i * math.pi / 12), 8 * math.sin(i * math.pi / 12)) for i in range(24)]
    display._polygon(hull, "#d9a514")
    display._polygon(_rect(-2, -4, 10, 8), "#1f2933")             # sail, forward of centre


_VEHICLE_DRAWERS = {
    "car": _draw_car,
    "boat": _draw_boat,
    "drone": _draw_drone,
    "submarine": _draw_submarine,
}
