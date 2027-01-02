#!/bin/sh
# UnitBox web — install on the Raspberry Pi.
#
# Run from wherever you copied this folder to:
#     chmod +x install.sh
#     ./install.sh
#
# It places the app in ~/unitbox-web, installs a systemd service
# (unitbox-web) that runs it at boot on port 8321, and starts it.
# Needs sudo once, for the systemd unit. Nothing is pip-installed:
# the app is Python 3 standard library only, and the Pi already
# has python3 for Klipper.

set -e

PORT=8321
SRC_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
RUN_USER="${SUDO_USER:-$(whoami)}"
HOME_DIR=$(getent passwd "$RUN_USER" | cut -d: -f6)
DEST="$HOME_DIR/unitbox-web"

echo "UnitBox web installer"
echo "  user:    $RUN_USER"
echo "  install: $DEST"
echo "  port:    $PORT"

# 1. place the app -------------------------------------------------
if [ "$SRC_DIR" != "$DEST" ]; then
    echo "Copying app files to $DEST ..."
    mkdir -p "$DEST"
    cp -r "$SRC_DIR/app.py" "$SRC_DIR/webrun.py" \
          "$SRC_DIR/calculators.py" "$SRC_DIR/conversion_functions.py" \
          "$SRC_DIR/converter.py" "$SRC_DIR/converter_gui.pyw" \
          "$SRC_DIR/qt_data.py" "$SRC_DIR/unitbox_state.py" \
          "$SRC_DIR/make_icons.py" "$SRC_DIR/README.md" "$DEST/"
    cp -r "$SRC_DIR/static" "$DEST/"
    # an existing state file travels with the folder, if present
    if [ -f "$SRC_DIR/converter_state.json" ]; then
        cp "$SRC_DIR/converter_state.json" "$DEST/"
        echo "  (carried over converter_state.json from the source folder)"
    fi
    if [ -f "$SRC_DIR/custom_tools.json" ]; then
        cp "$SRC_DIR/custom_tools.json" "$DEST/"
    fi
else
    echo "Already in $DEST — skipping the copy."
fi

# 2. systemd service -----------------------------------------------
echo "Installing the systemd service (sudo) ..."
TMP_UNIT=$(mktemp)
cat > "$TMP_UNIT" <<EOF
[Unit]
Description=UnitBox web app
After=network.target
Wants=network.target

[Service]
Type=simple
User=$RUN_USER
WorkingDirectory=$DEST
ExecStart=/usr/bin/python3 $DEST/app.py --port $PORT
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo cp "$TMP_UNIT" /etc/systemd/system/unitbox-web.service
rm -f "$TMP_UNIT"
sudo systemctl daemon-reload
sudo systemctl enable --now unitbox-web
sleep 1
sudo systemctl --no-pager --lines=0 status unitbox-web || true

# 3. what to do next -------------------------------------------------
cat <<EOF

Done. UnitBox is running on this Pi at http://127.0.0.1:$PORT

Next steps:

1. Put it on your tailnet over HTTPS (run once):
       tailscale serve --bg $PORT
   Check the address it is serving on:
       tailscale serve status

2. On the iPhone, open the address Tailscale shows
   (https://<this-pi>.<your-tailnet>.ts.net) in Safari,
   then Share -> Add to Home Screen. UnitBox now opens
   full-screen like an app.

3. Your desktop pins/history: copy your existing
   converter_state.json into $DEST/ (same folder as app.py),
   then restart the app:
       sudo systemctl restart unitbox-web

Useful commands:
    sudo systemctl status unitbox-web     # is it running?
    sudo systemctl restart unitbox-web    # restart it
    journalctl -u unitbox-web -f          # watch its log

Note: this Pi is powered from the printer's PSU, so UnitBox is
only reachable while the printer is switched on.
EOF
