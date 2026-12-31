# Building UnitBox.exe

The Qt edition ships as source; the Windows executable is built on
Windows (it can't be cross-built from Linux).

## The two commands

From this folder, in Command Prompt or PowerShell:

```
python -m pip install pyside6 matplotlib pyinstaller
python -m PyInstaller unitbox.spec
```

(or just double-click `build_exe.bat`, which runs the same two
commands)

That produces a **`dist\UnitBox\` folder** containing
**`UnitBox.exe`** and its libraries. Run `dist\UnitBox\UnitBox.exe`;
move the whole folder anywhere you like and run it from there.

## Notes

- The build is **onedir, not onefile**: the .exe loads its libraries
  straight from the folder, so it starts fast. A onefile build
  unpacks itself to a temp folder on every launch, which cost ~5 s
  of startup. If you ever want the single file back, flip
  `unitbox.spec` as described in its header comment — and take the
  slow start back with it.
- The app stores its data in `converter_state.json` **in the same
  folder as the .exe** (`dist\UnitBox\`) — the same filename and
  format as the Tk edition, so an existing state file (pins,
  history, presets, notes, profile) can be dropped in beside the
  .exe and carries straight over. If the folder isn't writable, it
  falls back to `%USERPROFILE%\converter_state.json`, same as before.
- `custom_tools.json` (your own calculators) also lives next to the
  .exe, as before.
- To run from source instead: `python unitbox_qt.py` (needs
  `pip install pyside6 matplotlib`).
