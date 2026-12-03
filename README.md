# Desktop Companion Suite

Desktop Companion Suite brings animated characters to your Windows desktop. The companion stays above other windows in a transparent overlay. You can drag it to a new spot, let it roam, or keep it sitting in place. It reacts to clicks and can show reminders for water, stretching, eye breaks, walking, and short rests.

## Install on Windows

Run `DesktopCompanionSetup.exe` on 64-bit Windows 10 or 11. The installer includes Python and the app's dependencies, runs per user, and adds a Start menu shortcut. You can also choose to add a desktop shortcut. If Desktop Companion is open during an upgrade, exit it from the tray first.

## Run from source

Use Windows 10 or 11 and Python with Tkinter. The project was checked with Python 3.14 and Tk 8.6. From the repository folder, run these commands in PowerShell or Command Prompt.

```powershell
python -m pip install Pillow pystray
python desktop_companion.pyw
```

The app opens with the saved character. Use `--char` with `Beru`, `Igris`, `Puppy`, `Cat`, `Spiderman`, or `Pip` to choose the initial character. To launch Pip, run this command.

```powershell
python desktop_companion.pyw --char Pip
```

Double-click `run_companion.bat` in File Explorer or use a character-specific launcher. Relaunching brings the running companion back into view. To change it while the app is open, use **Switch Companion** in the right-click menu or **Character** in the tray. [Main launcher](run_companion.bat)

## Companions

| Companion | Interactions and animations |
| --- | --- |
| Shadow Marshal Beru | Hovers and reacts to praise with shadow particles and cyan effects. |
| Blood-Red Commander Igris | Hovers and reacts to praise with knightly gestures and crimson effects. |
| Cute Golden Puppy | Sits, trots, and wags when petted. |
| Cute Cat | Loafs, walks, and reacts to petting with floating hearts. |
| Spider-Man | Swings on webs, crawls along screen edges, and responds to clicks with a web shot. |
| Pip the Hover Robot | Bobs, blinks, and reacts to clicks with a springy bounce. Right-click for **Pip Actions** and **Pip Finish**. |

## Controls and reminders

| Control | Action |
| --- | --- |
| Left-click | Pet, praise, or high-five the companion. |
| Double-click | Move the companion toward the clicked position. |
| Drag | Move the companion to a new spot. |
| Right-click | Open the menu to switch companions, change size, open Settings, or start a focus session. |
| `Ctrl+Shift+Q` | Hide or show the companion. |
| `Ctrl+G` | Toggle Floor Gravity, which keeps roaming near the bottom of the screen. |
| Sit Silently | Pause roaming at the dragged location. This action starts with a blank shortcut so `Ctrl+S` stays available in other apps. |
| `Ctrl+B` | Toggle Awake mode. It starts off. When enabled, it keeps Windows and the display awake. The toggle is also in **Settings → Companion**. |

Awake mode can nudge the mouse one pixel every 40 seconds while idle. Any mouse or keyboard activity starts a new 40-second wait. The app pauses nudges during focus sessions and while a mouse button or modifier key is held. If Desktop Companion has keyboard focus, it also generates a left Ctrl press and release inside its own window. To use only the Windows keep-awake request, clear **Simulate input after 40 seconds idle** under **Settings → Companion** and click **Apply**.

Open **Settings → Shortcuts** to change or disable any global shortcut. Enter a combination such as `Ctrl+Alt+P` or leave it blank. Drag the companion to a different monitor to move its roaming area. If a monitor is removed, the companion moves back into the primary monitor's work area. **Reduce motion** keeps a still pose and disables roaming while allowing dragging.

Open **Settings → Reminders** and check the actions you want to run automatically. Set each interval from 1 to 180 minutes. Unchecking an action keeps its interval for later. **Automatic reminders** pauses or resumes all checked actions, and **Apply** saves the changes and closes Settings. Use **Remind Me / Care** to trigger any reminder on demand or set a common interval for checked actions. Each card offers **Done** to start a new interval, **Snooze 5 min** to come back to it, and **Skip** to keep the existing schedule. Countdown timers and snoozes start fresh when you restart the app.

Open **Focus Session** from either menu to set a timer and start focusing. The companion stays still and holds automatic reminders until the timer ends. Reminders you request manually, including their snoozes, can still appear. Each character has its own greeting and celebrates a completed session. If the tray icon is hidden, look under the taskbar's hidden icons arrow.

The source app saves preferences in `deskpet_state.json` beside the script. The installed app uses `%LOCALAPPDATA%\Desktop Companion\deskpet_state.json`. An existing source install's shared reminder interval carries over to the individual reminder schedules on first use.

## Repository guide

| Path | Purpose |
| --- | --- |
| [desktop_companion.pyw](desktop_companion.pyw) | Shared Windows app. Tkinter handles the overlay, animation loop, and menus. Pillow renders character frames, pystray supplies the tray menu, and Windows APIs provide global hotkeys and Awake mode. |
| [desktop_puppy.pyw](desktop_puppy.pyw) | Standalone Puppy app and the Puppy renderer used by the shared app. The Puppy batch launcher opens Puppy in the shared suite. [run_puppy.bat](run_puppy.bat) |
| [desktop_beru.pyw](desktop_beru.pyw) | Standalone Beru and Igris app. Their named batch launchers open the shared app. |
| [desktop_beru_3d.html](desktop_beru_3d.html) | Separate Beru demo with an embedded 3D model. Open it in a WebGL-capable browser with internet access to load its Three.js dependencies. |
| [assets/](assets/) | Application icons, character artwork, and sprite images. |
| [process_sprites.py](process_sprites.py) | Sprite preparation utility. It also requires NumPy. |
| [installer/](installer/) | Build scripts for bundling the app and creating the Windows installer. |

## Build the installer

On 64-bit Windows, install Inno Setup and run these commands from the repository. Add `--compiler "C:\path\to\ISCC.exe"` if the build cannot locate the compiler. [Inno Setup downloads](https://jrsoftware.org/inno-setup/downloads)

```powershell
python -m pip install Pillow pystray "pyinstaller>=6.16,<7"
python installer/build.py
```

The installer build writes `dist/DesktopCompanionSetup.exe` and stages the bundled app under `.build/dist/Desktop Companion/`.

## Development checks

Run these from the project folder on a Windows desktop with the dependencies installed.

```powershell
python -B test_all_companions.py
python -B test_new_character_renderers.py
python -B -m unittest -v test_companion_workflows
```

These checks cover character renderers, Cat and Spider-Man artwork, reminder timing, duplicate launches, settings, focus completion, and simulated monitor removal. Use the console launch command from **Run from source** to see startup errors.

For more implementation detail, see the [project overview](PROJECT_IMPLEMENTATION_OVERVIEW.md), [Puppy notes](desktop_puppy_docs.md), and [Beru and Igris notes](desktop_beru_docs.md).
