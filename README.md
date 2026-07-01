# Scroll Wheel Spammer

A small Windows utility that continuously sends mouse wheel input while a key is held.

## Run

```powershell
python .\scroll_wheel_spammer.py
```

No third-party packages are required. The app uses Tkinter for the window and Windows APIs for key-state polling and mouse wheel input. It does not install a global keyboard hook, so normal Windows shortcuts such as Alt+Tab and Win-key shortcuts remain untouched.

## Defaults

- Forward: `Up`
- Backward: `Down`
- Speed: `20` wheel steps per second
- Binding mode: `Hold`

Click either key button to rebind it, then press the new key while the app window is focused. System shortcut keys such as Alt, Tab, Ctrl, Shift, and Win are blocked as bindings so the app does not interfere with Windows shortcuts.

Hold mode is the default; toggle mode is available from the window if you want press-on/press-off behavior.
