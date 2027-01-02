"""Compatibility shim for the shared test-suite.

The regression tests (tests/test_calculators.py, shared with the Tk
edition) load this filename to reach migrate_state_keys. In the Qt
edition the state code lives in unitbox_state.py — this shim simply
re-exports it so the same tests run against the same functions.
The Qt GUI itself is unitbox_qt.py.
"""

from unitbox_state import (  # noqa: F401
    FALLBACK_STATE_PATH,
    STATE_KEY_DROPS,
    STATE_KEY_REMAPS,
    STATE_PATH,
    load_state,
    migrate_state_keys,
    save_state_dict,
    write_state_file,
)
