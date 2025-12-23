# MicroPython gc stub with realistic Pi Pico values

import gc as _real_gc

# Approximate memory profile of real Pico MicroPython
_PICO_TOTAL = 260 * 1024   # 260 KB total RAM visible to MicroPython
_PICO_ALLOC = 80 * 1024    # Assume ~80 KB currently allocated

def mem_free():
    """Return a realistic amount of free memory like a real Pi Pico."""
    return _PICO_TOTAL - _PICO_ALLOC

def mem_alloc():
    """Return realistic allocated memory on a Pico."""
    return _PICO_ALLOC

def collect():
    """Run real CPython GC."""
    return _real_gc.collect()

def enable():
    return _real_gc.enable()

def disable():
    return _real_gc.disable()

def isenabled():
    return _real_gc.isenabled()
