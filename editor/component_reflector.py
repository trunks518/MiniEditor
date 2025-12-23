import importlib
import inspect
import os
import sys
from pathlib import Path
from editor.engine_link import EngineLink


def _patch_time_module():
    """
    Add MicroPython-style time functions (ticks_ms, ticks_us, etc.)
    to CPython's built-in time module.
    """
    import time as _time

    if not hasattr(_time, "ticks_ms"):
        def ticks_ms():
            return int(_time.time() * 1000)
        _time.ticks_ms = ticks_ms

    if not hasattr(_time, "ticks_us"):
        def ticks_us():
            return int(_time.time() * 1_000_000)
        _time.ticks_us = ticks_us

    if not hasattr(_time, "ticks_diff"):
        def ticks_diff(new, old):
            return new - old
        _time.ticks_diff = ticks_diff

    if not hasattr(_time, "sleep_ms"):
        def sleep_ms(ms):
            _time.sleep(ms / 1000.0)
        _time.sleep_ms = sleep_ms

    if not hasattr(_time, "sleep_us"):
        def sleep_us(us):
            _time.sleep(us / 1_000_000.0)
        _time.sleep_us = sleep_us


def load_engine_components():
    engine_path = Path(EngineLink.get_engine_path())
    if not engine_path.exists():
        print("⚠ Engine path not found:", engine_path)
        return {}

    engine_root = engine_path.parent

    # Add stubs LAST (fallback only)
    stubs_path = Path(__file__).resolve().parents[1] / "stubs"
    if stubs_path.exists() and str(stubs_path) not in sys.path:
        sys.path.append(str(stubs_path))

    # Add real engine FIRST
    if str(engine_path) not in sys.path:
        sys.path.insert(0, str(engine_path))

    _patch_time_module()

    try:
        module = importlib.import_module("MiniEngine.components.component")
    except Exception as e:
        print("⚠ Could not import MiniEngine.components.component:", e)
        print("Engine path:", engine_path)
        print("Engine root:", engine_root)
        print("sys.path:", sys.path[:5])
        return {}

    try:
        ComponentBase = getattr(module, "Component")
    except AttributeError:
        print("⚠ 'Component' base class not found in component.py")
        return {}

    results = {}
    for name, obj in inspect.getmembers(module, inspect.isclass):
        if issubclass(obj, ComponentBase) and obj is not ComponentBase:
            if name.endswith("Exception"):
                continue
            results[name] = obj

    return results

