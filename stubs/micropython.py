# Desktop stub for the MicroPython 'micropython' module.
# Just enough so MiniEngine imports without errors on PC.

def const(value):
    """Return value unchanged – on MicroPython this makes a ROM constant."""
    return value

def schedule(func, arg):
    """Call immediately on desktop – MicroPython schedules it."""
    try:
        func(arg)
    except Exception:
        pass

def mem_info(*args, **kwargs):
    """No-op on desktop."""
    return None

def qstr_info(*args, **kwargs):
    """No-op on desktop."""
    return None

def alloc_emergency_exception_buf(*args, **kwargs):
    """No-op on desktop."""
    return None


# --- Viper decorator stub ---
def viper(func):
    """
    Decorator used by MicroPython to compile functions to native code.
    On desktop CPython we just return the original function unchanged.
    """
    return func


# Dummy Viper pointer type
class ptr8:
    """Placeholder for MicroPython's Viper 'ptr8' type."""
    pass


# Make bare name 'ptr8' resolvable in modules that use it in annotations
import builtins
builtins.ptr8 = ptr8
