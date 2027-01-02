# UnitBox — web edition for the Raspberry Pi

The same UnitBox as the desktop app: all 125 tools in 9 modes, the
same engine files (`calculators.py`, `conversion_functions.py`),
the same `converter_state.json` schema — with a mobile web front
end instead of Qt, so it runs on the Pi and opens on the iPhone
like an app.

The server is Python 3 standard library only (`http.server`). No
pip installs, nothing to build. Charts are drawn in the browser as
SVG from the same chart data the desktop renders with matplotlib,
so every charted tool keeps its chart.

## Install on the Pi

1. **Copy this folder to the Pi**, e.g. from the laptop:

       scp -r unitbox-web pi@raspberry.local:~/

   (Any route works — the folder just needs to land on the Pi.)

2. **(Optional, do it before step 3 if you can) carry your
   desktop state over:** put your existing `converter_state.json`
   (the one beside the desktop app) into the copied folder. The
   installer carries it into place, and your pins, history, saved
   inputs, presets and settings arrive unchanged. You can also
   drop it in later — see below.

3. **Run the installer** on the Pi:

       cd ~/unitbox-web
       chmod +x install.sh
       ./install.sh

   It places the app in `~/unitbox-web`, installs a systemd
   service (`unitbox-web`, starts at boot, port **8321**) and
   starts it. It asks for your sudo password once, for systemd.

4. **Serve it over Tailscale HTTPS** (run once, it persists):

       tailscale serve --bg 8321
       tailscale serve status

   The status output shows your address:
   `https://<pi-name>.<tailnet>.ts.net`

5. **On the iPhone:** open that address in Safari, tap **Share →
   Add to Home Screen**. UnitBox gets its own icon and opens
   full-screen like a native app.

## Dropping your state file in later

Copy `converter_state.json` into `~/unitbox-web/` on the Pi (next
to `app.py`), then:

    sudo systemctl restart unitbox-web

Same the other way: the Pi's `converter_state.json` can be copied
back beside the desktop app and the desktop picks it up — the two
editions share one schema. If both are used in between, the files
diverge; whichever you copy over wins, so treat one as the master.

Custom tools work too: a `custom_tools.json` beside `app.py` is
loaded exactly as on the desktop.

## Good to know

- **The Pi is powered from the printer's PSU.** UnitBox is only
  reachable while the printer is switched on — when the printer
  goes off, the Pi (and the app) go off with it. State writes are
  atomic (temp file + rename), so a hard power cut can't truncate
  the state file.
- On the home LAN it's also reachable without Tailscale at
  `http://<pi-lan-address>:8321` — but the Add to Home Screen
  app experience needs the Tailscale HTTPS address.
- Klipper/Mainsail are untouched: UnitBox uses only port 8321.
- The Currency Converter downloads exchange rates once from
  open.er-api.com and caches them in the state file, exactly like
  the desktop; it works offline after that (the in-app Refresh
  rates button fetches fresh ones).

## Running it by hand (no systemd)

    python3 ~/unitbox-web/app.py --port 8321

## Files

- `app.py` — the HTTP server (stdlib only)
- `webrun.py` — the web runtime: value parsing, formatting and
  run logic mirroring the desktop front end
- `calculators.py`, `conversion_functions.py`, `converter.py`,
  `qt_data.py`, `unitbox_state.py` — the engine, copied verbatim
  from the Qt tree (plus `converter_gui.pyw`, the test shim)
- `static/` — the page, styles, app script, service worker,
  manifest and icons
- `make_icons.py` — regenerates the icons (stdlib only)
- `tests/` — the engine regression suite:
  `python3 -m pytest tests/ -q` → 104 passed
- `install.sh`, `unitbox-web.service` — the Pi install
  (the `.service` file is a reference copy; `install.sh` writes
  the real one with your user and home path filled in)
