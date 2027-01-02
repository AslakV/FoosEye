"""Keeps the picture moving: long calculations on the side, the full speed of the computer, and a log that shows what was slow.

  prepare()     once at the start
  aside(f, ..)  works out f(...) in a second process, so that the tracker does not have to wait for it. Same answer, or the same error
  Watch         writes speed.log: how many pictures were shown and measured, and what took long
"""
import multiprocessing, os, platform, signal, sys, threading, time
from collections import defaultdict

_pool, _lock = None, threading.Lock()


def prepare(calm=False):
    """calm: for work in the background, which everything else goes before.
    Windows slows programs down that have no window in front, and runs them on the small cores. FoosEye has its window in
    the browser, so it would always be hit."""
    import cv2
    cv2.setNumThreads(2)                                     # the work is split into threads already. Many more only wait for each other
    sys.setswitchinterval(.001)                              # threads take turns more often: a long calculation holds up the others less
    if os.name != "nt":
        if calm:
            os.nice(10)
        return
    try:
        import ctypes
        from ctypes import wintypes

        class State(ctypes.Structure):
            _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        s = State(1, 1 | 4, 0)                               # execution speed and timer: never throttle
        me = k.GetCurrentProcess()
        if not k.SetProcessInformation(me, 4, ctypes.byref(s), ctypes.sizeof(s)):
            s = State(1, 1, 0)                               # Windows 10 does not know the timer
            k.SetProcessInformation(me, 4, ctypes.byref(s), ctypes.sizeof(s))
        k.SetPriorityClass(me, 0x4000 if calm else 0x8000)   # a little below or above normal
    except Exception:
        pass                                                 # it runs without this too


def power():
    """On Windows: mains or battery, and is it saving power?"""
    if os.name != "nt":
        return "unknown"
    try:
        import ctypes

        class S(ctypes.Structure):
            _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_byte), ("percent", ctypes.c_byte), ("saver", ctypes.c_byte), ("a", ctypes.c_ulong), ("b", ctypes.c_ulong)]
        s = S()
        ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s))
        return ("mains" if s.ac == 1 else "battery %d%%" % s.percent) + (", battery saver on" if s.saver == 1 else "")
    except Exception:
        return "unknown"


# ------------------------------------------------------------ a second process
def _begin():
    signal.signal(signal.SIGINT, signal.SIG_IGN)             # Ctrl+C is for the main program


def table_in(frame, prof, wide):
    from ..table import calibrate
    cam, err = calibrate(frame, prof, wide)
    return list(cam.p), cam.w, cam.h, err


def habits(who):
    return who.habits()


def aside(f, *a):
    global _pool
    from concurrent.futures.process import BrokenProcessPool, ProcessPoolExecutor
    try:
        with _lock:
            if _pool is None:
                _pool = ProcessPoolExecutor(1, multiprocessing.get_context("spawn"), _begin)
            job = _pool.submit(f, *a)
        return job.result()
    except (BrokenProcessPool, OSError, RuntimeError):       # not possible on this computer: do it here
        with _lock:
            _pool = None
        return f(*a)


def find_table(frame, prof, wide):
    """table.calibrate in the second process"""
    from ..table import Camera
    p, w, h, err = aside(table_in, frame, prof, wide)
    return Camera(p, w, h), err


def stop():
    global _pool
    with _lock:
        if _pool is not None:
            _pool.shutdown(wait=False, cancel_futures=True)
        _pool = None


# ------------------------------------------------------------ the log
class Watch:
    def __init__(self, file):
        self.file, self.lock = file, threading.Lock()
        self.clear()

    def clear(self):
        self.t, self.n, self.sum, self.top = time.perf_counter(), defaultdict(int), defaultdict(float), defaultdict(float)
        self.last = None

    def note(self, name, seconds):
        with self.lock:
            self.n[name] += 1
            self.sum[name] += seconds
            self.top[name] = max(self.top[name], seconds)

    def shown(self):
        """A new picture is on the screen"""
        t = time.perf_counter()
        if self.last is not None:
            self.note("gap", t - self.last)
            if t - self.last > .25:
                self.note("freeze", t - self.last)
        self.last = t

    def write(self, line):
        try:
            os.makedirs(os.path.dirname(self.file), exist_ok=True)
            if os.path.exists(self.file) and os.path.getsize(self.file) > 400000:
                os.replace(self.file, self.file + ".old")
            with open(self.file, "a", encoding="utf-8") as fh:
                fh.write(time.strftime("%Y-%m-%d %H:%M:%S  ") + line + "\n")
        except OSError:
            pass

    def begin(self, name, src, extra=""):
        import cv2
        import numpy
        from .. import VERSION, fast
        self.write("--- %s, %.4g pictures/s%s. FoosEye %s, tracker %s, Python %s, OpenCV %s, numpy %s, %s, %s processors, power: %s" % (name, src.fps, extra, VERSION, fast.KIND, platform.python_version(), cv2.__version__, numpy.__version__, platform.platform(), os.cpu_count(), power()))
        self.clear()

    def tell(self, more):
        """One line for the last seconds"""
        with self.lock:
            dt, n, s, top = time.perf_counter() - self.t, self.n, self.sum, self.top
            last = self.last
            self.clear()
            self.last = last
        ms = lambda k: "%s %.0f/%.0f ms" % (k, 1000 * s[k] / n[k], 1000 * top[k]) if n[k] else ""
        self.write("shown %.1f/s, measured %.1f/s, frozen %d times (%.1f s, longest %.2f)  %s | average/longest: %s" % (
            n["gap"] / dt, n["step"] / dt, n["freeze"], s["freeze"], top["freeze"], more, ", ".join(v for v in map(ms, ("read", "step", "extra", "jpeg", "tape", "draw")) if v)))
