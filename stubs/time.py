# Desktop stub for MicroPython 'time' module
# Emulates the subset of functions MiniEngine uses

import time as _time

def time():
    """Return seconds since epoch (same as MicroPython's time.time())."""
    return _time.time()

def sleep(seconds):
    """Sleep in seconds."""
    _time.sleep(seconds)

def sleep_ms(ms):
    """Sleep in milliseconds."""
    _time.sleep(ms / 1000.0)

def sleep_us(us):
    """Sleep in microseconds."""
    _time.sleep(us / 1_000_000.0)

def ticks_ms():
    """Return increasing millisecond counter."""
    return int(_time.time() * 1000)

def ticks_us():
    """Return increasing microsecond counter."""
    return int(_time.time() * 1_000_000)

def ticks_diff(new, old):
    """Return difference between two tick counters."""
    return new - old
