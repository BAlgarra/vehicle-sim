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
- What happens when the user presses a key while the vehicle is on its way to
  a clicked point?
- What happens when the vehicle arrives at a clicked point?
- What happens at the edge of the world?
- Known problems:
- What you would do next with more time:
- Resources you used (documentation, tutorials, AI tools, anything else):
