# UnitBox — web edition

The same UnitBox as the desktop app: all 125 tools in 9 modes, the
same engine files (`calculators.py`, `conversion_functions.py`),
the same `converter_state.json` schema — with a mobile web front
end instead of Qt.

Hosted on the home server (an old HP laptop running Ubuntu
Server, hostname `laptop-server`) in a Docker container. The Pi
install this edition was originally built for never happened;
the laptop server replaced it.

The server is Python 3 standard library only (`http.server`). No
pip installs, nothing to build. Charts are drawn in the browser
as SVG from the same chart data the desktop renders with
matplotlib, so every charted tool keeps its chart.

## Where it runs

- Container: `unitbox` (`python:3.12-slim`, `--restart
  unless-stopped`), code bind-mounted from `~/unitbox` on the
  server, port **8321**.
- On the home LAN: http://192.168.68.118:8321
- Over Tailscale, from anywhere: http://100.96.199.72:8321
- On the iPhone: open either address and **Share → Add to Home
  Screen** — UnitBox gets its own icon and opens full-screen
  like a native app.

## Updating it

The working copy is `~/workspace/unitbox-web`; the GitHub repo
mirrors the server version. Deploy by copying the changed files
over the server's mount and restarting the container:

    scp <files> marcus@100.96.199.72:~/unitbox/   # static files go in ~/unitbox/static/
    ssh marcus@100.96.199.72 'docker restart unitbox'

Static files (`static/`) are served per request, so CSS/JS
changes only need the copy — and a service-worker version bump
in `static/sw.js` so clients pick them up.

## Saving behaviour

Save is the single gate for all persistence. A run writes
nothing — no saved inputs, no history entry, no bench tile —
unless the **Save** button is pressed. Unit conversions and
date tools never write history or reach the bench at all, even
when saved. Everything else about the state is shared with the
desktop app: one `converter_state.json` schema, so the file can
be copied between editions and both pick it up (pins, history,
saved inputs, profile, settings). If both are used in between,
the files diverge; whichever you copy over wins, so treat one
as the master.

Custom tools work too: a `custom_tools.json` beside `app.py` is
loaded exactly as on the desktop.

## Good to know

- The Currency Converter downloads exchange rates once from
  open.er-api.com and caches them in the state file, exactly
  like the desktop; it works offline after that (the in-app
  Refresh rates button fetches fresh ones).
- State writes are atomic (temp file + rename), so a hard power
  cut can't truncate the state file.

## Running it by hand (no Docker)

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
- `static/vendor/` — vendored libraries, served locally (no
  CDN, no build step): ECharts 5.6 (line/bar/stack charts, with
  the hand-drawn SVG renderers kept as fallback; gauge,
  resistor and swatch stay SVG) and Lucide 0.469 (UI icons)
- `static/fonts/` — self-hosted variable fonts: Space Grotesk
  (display type) and JetBrains Mono (readouts). The woff2
  binaries live on the server and in the workspace but not in
  git (the connector push is text-only); re-download them from
  Google Fonts if ever lost
- `make_icons.py` — regenerates the icons (stdlib only)
- `tests/` — the engine regression suite:
  `python3 -m pytest tests/ -q` → 104 passed
- `install.sh`, `unitbox-web.service` — the original Pi
  installer, kept for reference; not how it's hosted now
