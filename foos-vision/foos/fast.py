"""The slowest calculations of the tracker as compiled code: how well does the picture fit a figure at every angle, where is
something yellow, and is this the same picture as before?

The code is native/fast.c, built into fast_windows.dll and fast_linux.so by native/build.py. While it runs, other threads can run
too, so the rods are really worked on side by side. They are the same calculations as in tracker.py and session.py, and
tests/check_fast.py compares them. If the file cannot be loaded (another kind of computer, or it is not allowed there), ON is False and FoosEye
works everything out in Python, only slower. For a comparison this can be forced: set FOOSEYE_PLAIN=1
"""
import ctypes, os, platform
import numpy as np

VERSION = 1
ON, KIND, _where, _fit, _yellow, _smaller = False, "Python", None, None, None, None
F, I = np.float32, np.int64


def _load():
    global ON, KIND, _where, _fit, _yellow, _smaller
    name = dict(Windows="fast_windows.dll", Linux="fast_linux.so").get(platform.system())
    if os.environ.get("FOOSEYE_PLAIN") or name is None or platform.machine().lower() not in ("amd64", "x86_64"):
        return
    try:
        lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), name))
        if lib.version() != VERSION:
            return
        kind = "avx2" if lib.avx2() else "any"
        i, f, p = ctypes.c_int, ctypes.c_float, ctypes.c_void_p
        _where, _fit = getattr(lib, "where_" + kind), getattr(lib, "fit_" + kind)
        _yellow, _smaller = getattr(lib, "yellow_" + kind), getattr(lib, "smaller_" + kind)
        _where.restype = _fit.restype = _yellow.restype = _smaller.restype = None
        _yellow.argtypes, _smaller.argtypes = [i] + [p] * 5, [p, ctypes.c_int64, i, i, i, p]
        _where.argtypes = [i] * 4 + [p] * 8
        _fit.argtypes = [i] * 4 + [p] * 4 + [i, i, f] + [p] * 11 + [f, f, f, p]
        ON, KIND = True, "compiled" + (", AVX2" if kind == "avx2" else "")
    except (OSError, AttributeError):
        pass


_load()


class Shape:
    """What stays the same for one rod, as the compiled code wants it"""
    def __init__(self, tr, r):
        c, a = tr.cam, lambda v, t=F: np.ascontiguousarray(v, t)
        self.V, self.X = r.w.shape[1:]
        assert self.V * self.X <= 512
        self.g = np.array([c.R[0, 0], c.R[1, 0], c.R[2, 0], c.f, c.k1, c.w / 2, c.h / 2], F)
        self.keep = [a(tr.XO), a(r.leg), a(r.cam), a(r.w), a(r.surf, np.int32), a(r.lit), a(r.sh_w), a(r.sh_t), a(r.kx), a(tr.local)]
        self.at = [v.ctypes.data for v in self.keep]
        self.look = None
        self.more = float(c.centre[0]), float(tr.lamp[0]), float(tr.shade)

    def colours(self, r):
        if self.look is None or self.look[0] is not r.mean:      # new after the colours have been learned
            k = [np.ascontiguousarray(v, F) for v in (r.mean, r.isd, r.lognorm)]
            self.look = r.mean, k, [v.ctypes.data for v in k]
        return self.look[2]


def where(s, idx, xf, foot):
    """-> where in the picture is every sampled point: figures x angles, points, 2"""
    uv = np.empty((len(xf) * len(idx), s.V * s.X, 2), F)
    _where(len(xf), len(idx), s.V, s.X, idx.ctypes.data, xf.ctypes.data, s.at[0], foot.ctypes.data, s.at[1], s.at[2], s.g.ctypes.data, uv.ctypes.data)
    return uv


def yellow(lab, loc, mask):
    """-> how yellow every point is (0 to 1), and 1 where it is more than 0.3"""
    y, m = np.empty(mask.shape, F), np.empty(mask.shape, np.uint8)
    lab, loc, mask = np.ascontiguousarray(lab, np.uint8), np.ascontiguousarray(loc, F), np.ascontiguousarray(mask, np.uint8)
    _yellow(mask.size, lab.ctypes.data, loc.ctypes.data, mask.ctypes.data, y.ctypes.data, m.ctypes.data)
    return y, m


def smaller(im, s):
    """The picture made s times smaller, like cv2.resize with INTER_AREA"""
    h, w = im.shape[0] // s, im.shape[1] // s
    out = np.empty((h, w, 3), np.uint8)
    _smaller(im.ctypes.data, im.strides[0], w, h, s, out.ctypes.data)
    return out


def fit(s, r, idx, xf, lab, uv, local, k):
    """-> average log-likelihood of every angle"""
    out, (m, d, n) = np.empty(len(idx)), s.colours(r)
    _fit(len(xf), len(idx), s.V, s.X, idx.ctypes.data, lab.ctypes.data, uv.ctypes.data, s.at[9], local.shape[0], local.shape[1], k, xf.ctypes.data, s.at[0],
         s.at[3], s.at[4], m, d, n, s.at[5], s.at[6], s.at[7], s.at[8], *s.more, out.ctypes.data)
    return out
