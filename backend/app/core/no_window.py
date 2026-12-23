import functools
import os
import subprocess
import sys

NO_WINDOW = 0x08000000
OWN_CONSOLE = 0x00000008 | 0x00000010
FLAGS_AT = 13
MARK = "_formref_no_window"


def flags(given: int) -> int:
    if given & OWN_CONSOLE:
        return given
    return given | NO_WINDOW


def installed() -> bool:
    return getattr(subprocess.Popen.__init__, MARK, False)


def install(platform: str = sys.platform) -> bool:
    if platform != "win32":
        return False
    if installed():
        return True
    original = subprocess.Popen.__init__

    @functools.wraps(original)
    def start(self, *args, **kwargs):
        if len(args) > FLAGS_AT:
            args = (*args[:FLAGS_AT], flags(args[FLAGS_AT] or 0), *args[FLAGS_AT + 1 :])
        else:
            kwargs["creationflags"] = flags(kwargs.get("creationflags") or 0)
        return original(self, *args, **kwargs)

    setattr(start, MARK, True)
    subprocess.Popen.__init__ = start
    return True


def hold_console(platform: str = sys.platform) -> bool:
    if platform != "win32":
        return False
    import ctypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    if kernel.GetConsoleProcessList(ctypes.byref(ctypes.c_uint32()), 1):
        return True
    program = os.path.join(os.environ.get("SystemRoot") or r"C:\Windows", "System32", "cmd.exe")
    try:
        lender = subprocess.Popen([program, "/d", "/q", "/k", "echo ready"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    except OSError:
        return False
    try:
        lender.stdout.readline()
        return bool(kernel.AttachConsole(ctypes.c_uint32(lender.pid)))
    finally:
        lender.kill()
        lender.communicate()
