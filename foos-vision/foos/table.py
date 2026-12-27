"""Find the table in a camera picture and work out where the camera is.

No AI: red rails -> eight evenly spaced shiny rods -> least-squares camera pose.
"""
import json, os
import cv2
import numpy as np
from scipy.optimize import least_squares
from scipy.signal import find_peaks

PROFILE = os.path.join(os.path.dirname(__file__), "bonzini_b90.json")


class CalibrationError(RuntimeError):
    pass


def load_profile(path=PROFILE):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- camera model
class Camera:
    """Pinhole camera + one lens-distortion term. p = f/width, k1, rvec, tvec."""

    def __init__(self, p, w, h):
        self.p, self.w, self.h = np.asarray(p, float), w, h
        self.f = self.p[0] * w
        self.k1 = self.p[1]
        self.R = cv2.Rodrigues(self.p[2:5])[0]
        self.t = self.p[5:8]
        self.centre = -self.R.T @ self.t

    def project(self, P):
        P = np.asarray(P, float)
        c = P @ self.R.T + self.t
        x, y = c[..., 0] / c[..., 2], c[..., 1] / c[..., 2]
        q = 1 + self.k1 * (x * x + y * y)
        return np.stack([self.f * x * q + self.w / 2, self.f * y * q + self.h / 2], -1)

    def to_plane(self, uv, z):
        """Image points -> table coordinates (X, Y) at height z."""
        uv = np.asarray(uv, float)
        xd = (uv[..., 0] - self.w / 2) / self.f
        yd = (uv[..., 1] - self.h / 2) / self.f
        x, y = xd.copy(), yd.copy()
        for _ in range(5):
            q = 1 + self.k1 * (x * x + y * y)
            x, y = xd / q, yd / q
        d = np.stack([x, y, np.ones_like(x)], -1) @ self.R
        s = (z - self.centre[2]) / d[..., 2]
        return self.centre[:2] + d[..., :2] * s[..., None]


# ------------------------------------------------------------ measuring lines
def _rails(img):
    h, w = img.shape[:2]
    H, S, V = cv2.split(cv2.cvtColor(img, cv2.COLOR_BGR2HSV))
    m = (((H < 9) | (H > 172)) & (S > 170) & (V > 90)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 3:
        raise CalibrationError("Could not find the two red side rails.")
    big = [i for i in np.argsort(-st[1:, 3])[:2] + 1]
    if st[big[1], 3] < 0.3 * h:
        raise CalibrationError("Only one red side rail is visible.")
    big.sort(key=lambda i: st[i, 0] + st[i, 2] / 2)
    a = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2LAB), (3, 3), 0)[..., 1].astype(np.float32)
    out = []
    for side, i in enumerate(big):
        mask = lab == i
        ys = np.where(mask.any(1))[0]
        pts = []
        for y in ys[::2]:
            xs = np.where(mask[y])[0]
            pts.append((xs.max() if side == 0 else xs.min(), y))
        c, pts = _robust_line(np.array(pts, float), h)
        # refine: inner edge = where red fades halfway into the wood
        r, rng = [], 0.035 * w
        for y in range(int(ys.min()) + 2, int(ys.max()) - 2, max(1, h // 360)):
            x0 = np.polyval(c, y)
            o = np.arange(-rng * .5, rng, .5) * (1 if side == 0 else -1)
            v = cv2.remap(a, (x0 + o)[None].astype(np.float32), np.full((1, len(o)), y, np.float32), 1)[0]
            red, wood = v[:int(rng)].max(), np.median(v[-int(rng * .4):])
            if red - wood < 20:
                continue
            j = np.where(v > (red + wood) / 2)[0]
            r.append((x0 + o[j[-1]], y))
        if len(r) < 20:
            raise CalibrationError("The side rails are too covered to measure.")
        out.append(_robust_line(np.array(r, float), h) + ((ys.min(), ys.max()),))
    return out


def _robust_line(p, h):
    k = np.ones(len(p), bool)
    for _ in range(8):
        c = np.polyfit(p[k, 1], p[k, 0], 1)
        e = np.abs(np.polyval(c, p[:, 1]) - p[:, 0])
        k = e < max(1.5 * h / 1080, 2.5 * np.median(e[k]))
    return c, p[k]


def _direction(ridge, A, h):
    """The rods can lie at any slope in the picture when the camera looks from a corner or from the side.
    Finds the slope that brings out the most bright lines. -> slope in the middle, change from top to bottom"""
    q = 3                                                    # a rough look is enough
    g = cv2.dilate(np.clip(ridge, 0, 15), np.ones((3, 1)))[::q, ::q]
    n, t = g.shape[0], np.linspace(.08, .92, 60)
    S = np.arange(-.5, .501, .01) * n
    R, y = np.zeros((n, len(S)), np.float32), np.arange(n)
    for i, dy in enumerate(S):
        yl, yr = y - dy / 2, y + dy / 2
        xl, xr = np.polyval(A[0][0], yl * q) / q, np.polyval(A[1][0], yr * q) / q
        R[:, i] = cv2.remap(g, (xl[:, None] * (1 - t) + xr[:, None] * t).astype(np.float32), (yl[:, None] * (1 - t) + yr[:, None] * t).astype(np.float32), 1).mean(1)
    best = None
    for a in np.arange(-.4, .401, .01):
        for b in np.arange(-.5, .501, .05):
            i = np.clip(np.round((a + b * (y / n - .5) + .5) / .01), 0, len(S) - 1).astype(int)
            v = R[y, i]
            top = np.sort(v[find_peaks(v, distance=max(2, n // 34))[0]])[-9:].sum() - .5 * abs(a) - .2 * abs(b)
            if best is None or top > best[0]:
                best = (top, a, b)
    return best[1] * h, best[2] * h


def measure(img, wide=False):
    """wide: allow any direction of the rods (camera at a corner or beside the table)"""
    h, w = img.shape[:2]
    A = _rails(img)
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    d = max(3, round(h / 180))
    gb = cv2.GaussianBlur(g, (0, 0), h / 900)
    ridge = np.clip(gb - np.maximum(np.roll(gb, d, 0), np.roll(gb, -d, 0)), -5, 25)
    slopes = np.arange(-40, 41) * h / 1080
    ts = np.linspace(.06, .94, 200)

    def scan(tilt=0.0, turn=0.0):
        """How bright a line is there from rail to rail, at every height and slope? tilt, turn: slope in the middle
        of the picture and how it changes on the way down (camera not in line with the table)."""
        R, y = np.zeros((h, len(slopes))), np.arange(h)
        base = tilt + turn * (y / h - .5)
        for k, dy in enumerate(slopes):
            yl, yr = y - (base + dy) / 2, y + (base + dy) / 2
            xl, xr = np.polyval(A[0][0], yl), np.polyval(A[1][0], yr)
            X = (xl[:, None] * (1 - ts) + xr[:, None] * ts).astype(np.float32)
            Y = (yl[:, None] * (1 - ts) + yr[:, None] * ts).astype(np.float32)
            R[:, k] = cv2.remap(ridge, X, Y, 1).mean(1)
        return R, base
    if wide:
        tilt, turn = _direction(ridge, A, h)
    else:
        tilt, turn = 0.0, 0.0
    R, base = scan(tilt, turn)
    r, k = R.max(1), R.argmax(1)
    slope = base + slopes[k]
    pk, _ = find_peaks(r, distance=h * .03, height=3)
    wins = []
    for n in (8, 7):  # 7: the nearest goalkeeper rod can hide behind the cabinet
        for s in range(len(pk) - n + 1):
            y, i = pk[s:s + n].astype(float), np.arange(n) * 1.
            q = np.linalg.lstsq(np.c_[i, np.ones(n), -i * y], y, rcond=None)[0]
            e = np.abs((q[0] * i + q[1]) / (q[2] * i + 1) - y).max() / h * 1000
            sc = np.minimum(r[pk[s:s + n]], 15).mean() - 3 * e - (8 - n) * 3
            wins.append((sc, s, n))
    if not wins:
        raise CalibrationError("Could not find the rods.")
    wins.sort(reverse=True)
    out = []
    for win in wins[:4]:
        try:
            out.append(_measure_window(img, A, ridge, slope, pk[win[1]:win[1] + win[2]], d))
        except CalibrationError as x:
            err = x
    if not out:
        raise err
    return out


def _measure_window(img, A, ridge, slope, peaks, d):
    h, w = img.shape[:2]
    rods = []
    for p in peaks:
        dy = slope[p]
        yl, yr = p - dy / 2, p + dy / 2
        xl, xr, pts = np.polyval(A[0][0], yl), np.polyval(A[1][0], yr), []
        yy = np.arange(-d * 1.5, d * 1.5 + .1, .25)
        for t in np.linspace(.08, .92, 15):
            x, y = xl + (xr - xl) * t, yl + (yr - yl) * t
            v = cv2.remap(ridge, np.full((1, len(yy)), x, np.float32), (y + yy)[None].astype(np.float32), 1)[0]
            if v.max() > 5:
                j = v > v.max() * .6
                pts.append((x, y + (yy[j] * v[j]).sum() / v[j].sum()))
        if len(pts) < 4:
            raise CalibrationError("A rod is too covered to measure.")
        rods.append(np.array(pts))
    # edge between wooden side strip and playfield
    lab = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2LAB), (3, 3), 0).astype(np.float32)
    ab = lab[..., 1] + lab[..., 2]
    ry = [q[:, 1].mean() for q in rods]
    E = [[], []]
    for y in range(int(ry[1]), int(ry[-1]), 3):
        if min(abs(y - q) for q in ry) < h / 100:
            continue
        a, b = np.polyval(A[0][0], y), np.polyval(A[1][0], y)
        W = b - a
        G = np.median(ab[y, max(0, int(a + .25 * W)):int(a + .75 * W)])
        for sd in (0, 1):
            o = np.arange(.01 * W, .16 * W, .5)
            xs = a + o if sd == 0 else b - o
            v = cv2.remap(ab, xs[None].astype(np.float32), np.full((1, len(xs)), y, np.float32), 1)[0]
            wood = np.percentile(v[:int(.06 * W / .5)], 60)
            j = np.where(v > (wood + G) / 2)[0]
            if wood - G > 8 and len(j):
                E[sd].append((xs[j[-1]], y))
    field = [_robust_line(np.array(e, float), h)[1] if len(e) > 10 else np.zeros((0, 2)) for e in E]
    rail = [a[1][(a[1][:, 1] > ry[0]) & (a[1][:, 1] < ry[-1])][::3] for a in A]
    return dict(rods=rods, rail=rail, field=field)


# ------------------------------------------------------------------- solve pose
def _offset(pts, L, ax):
    o = 1 - ax
    u, v = L[:, o], L[:, ax]
    if u[-1] < u[0]:
        u, v = u[::-1], v[::-1]
    r = np.interp(pts[:, o], u, v)
    lo, hi = pts[:, o] < u[0], pts[:, o] > u[-1]
    r[lo] = v[0] + (pts[lo, o] - u[0]) * (v[1] - v[0]) / (u[1] - u[0] + 1e-9)
    r[hi] = v[-1] + (pts[hi, o] - u[-1]) * (v[-1] - v[-2]) / (u[-1] - u[-2] + 1e-9)
    return pts[:, ax] - r


def rod_y(i, prof):
    return (3.5 - i) * prof["rod_spacing"]


def _starts(m, w, h, prof, wide):
    """First guesses for the place of the camera"""
    out = []
    if wide:                                                 # from the ends of the rods, for several focal lengths
        P, uv = [], []
        W = prof["wall_width"] / 2
        L = [np.polyfit(q[:, 1], q[:, 0], 1) for q in m["rail"]]
        for i, q in enumerate(m["rods"]):
            c = np.polyfit(q[:, 0], q[:, 1], 1)
            for sg, r in zip((-1, 1), L):
                y = (c[0] * r[1] + c[1]) / (1 - c[0] * r[0])
                P.append([sg * W, rod_y(i, prof), (prof["rod_height"] + prof["rail_height"]) / 2])
                uv.append([np.polyval(r, y), y])
        P, uv = np.array(P), np.array(uv)
        for f in (.5, .65, .8, 1.0, 1.3, 1.8):
            K = np.array([[f * w, 0, w / 2], [0, f * w, h / 2], [0, 0, 1.0]])
            ok, r, t = cv2.solvePnP(P, uv, K, None, flags=cv2.SOLVEPNP_ITERATIVE)
            if ok:
                p = np.r_[f, 0, r[:, 0], t[:, 0]]
                out.append((np.abs(Camera(p, w, h).project(P) - uv).mean(), p))
        return [p for _, p in sorted(out, key=lambda q: q[0])[:2]]
    for tilt in (20, 45, 60):
        a = np.radians(tilt)
        c = np.array([0, -1.4 * np.sin(a), 1.4 * np.cos(a)])
        z = -c / np.linalg.norm(c)
        x = np.array([1., 0, 0])
        R = np.stack([x, np.cross(z, x), z])
        out.append(np.r_[.75, 0, cv2.Rodrigues(R)[0][:, 0], -R @ c])
    return out


def solve(m, w, h, prof, wide=False):
    S = h / 1080

    def residual(p, prior=True):
        cam, o = Camera(p, w, h), []
        for i, q in enumerate(m["rods"]):
            L = cam.project(np.c_[np.linspace(-.5, .5, 9), np.full(9, rod_y(i, prof)), np.full(9, prof["rod_height"])])
            o.append(_offset(q, L, 1) / np.sqrt(len(q)) * 3)
        yy = np.linspace(-.8, .8, 13)
        for sd, sg in ((0, -1), (1, 1)):
            for q, x, z in ((m["rail"][sd], prof["wall_width"] / 2, prof["rail_height"]),
                            (m["field"][sd], prof["field_width"] / 2, 0)):
                if len(q):
                    L = cam.project(np.c_[np.full(13, sg * x), yy, np.full(13, z)])
                    o.append(_offset(q, L, 0) / np.sqrt(len(q)) * 3)
        o = np.concatenate(o) / S
        return np.r_[o, p[1] * 10] if prior else o

    best = None
    for start in _starts(m, w, h, prof, wide):
        s = least_squares(residual, start, loss="soft_l1", f_scale=1.5, x_scale=.1, max_nfev=150)
        if best is None or s.cost < best.cost:
            best = s
    o, n, px = residual(best.x, False) * S, 0, []
    for q in m["rods"] + [q for sd in (0, 1) for q in (m["rail"][sd], m["field"][sd]) if len(q)]:
        px.append(np.abs(o[n:n + len(q)]) * np.sqrt(len(q)) / 3)
        n += len(q)
    return Camera(best.x, w, h), float(np.median(np.concatenate(px)))


def background(path, n=25, start=0.0, end=1.0):
    """Median of frames spread over the video: removes most of the moving things."""
    cap = cv2.VideoCapture(path)
    N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fr = []
    for i in range(n):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(N * (start + (end - start) * i / n)))
        ok, x = cap.read()
        if ok:
            fr.append(x)
    cap.release()
    if not fr:
        raise CalibrationError("Could not read " + path)
    return np.median(np.stack(fr), 0).astype(np.uint8)


def far_end(img, cam, prof):
    """Where along the table does the green stop and the wooden end wall begin? (Y, strength)
    The rods are evenly spaced, so only this tells which rod is which."""
    lab = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2LAB), (3, 3), 0).astype(np.float32)
    ab = lab[..., 1] + lab[..., 2]
    Y = np.arange(.27, .98, .004)
    g = prof["goal_width"] / 2
    X = np.r_[np.linspace(-.30, -g - .03, 12), np.linspace(g + .03, .30, 12)]
    G = np.stack(np.meshgrid(X, Y), -1)
    uv = cam.project(np.concatenate([G, np.zeros(G.shape[:2] + (1,))], -1)).astype(np.float32)
    p = np.median(cv2.remap(ab, uv, None, 1), 1)
    inside = (uv[..., 1] > 2).all(1)
    e = np.array([p[i:i + 8].mean() - p[i - 8:i].mean() if inside[i - 8:i + 8].all() else 0 for i in range(8, len(p) - 8)])
    j = int(e.argmax())
    return float(Y[j + 8]), float(e[j])


def anchor(img, cam, prof):
    """Correct the rod numbering if the far end shows it is off by one or more rods."""
    y, s = far_end(img, cam, prof)
    if s < 6:
        return cam, None
    n = round((y - prof["field_length"] / 2 - .015) / prof["rod_spacing"])
    if n:
        p = cam.p.copy()
        p[5:8] += cam.R[:, 1] * n * prof["rod_spacing"]
        cam = Camera(p, cam.w, cam.h)
    return cam, y - n * prof["rod_spacing"] - prof["field_length"] / 2


def calibrate(img, prof, wide=False):
    """Find the table in one picture. -> Camera, error in pixels. The goals must be at the top and bottom.
    wide: also for a camera beside the table or at a corner (slower)."""
    h, w = img.shape[:2]
    best = None
    for m in measure(img, wide):    # a few ways to number the rods; the 3D fit tells which is right
        cam, err = solve(m, w, h, prof, wide)
        for sd in (0, 1) if wide and err > .5 * h / 1080 else ():      # seen from the side, one edge of the green can be hidden
            c, e = solve(dict(m, field=[np.zeros((0, 2)) if k == sd else q for k, q in enumerate(m["field"])]), w, h, prof, wide)
            if e < .75 * err:
                cam, err = c, e
        if best is None or err < best[1]:
            best = (cam, err)
        if err < .7 * h / 1080:
            break
    cam, err = best
    if err > 1.1 * h / 1080:
        raise CalibrationError("Found something, but it does not fit the table model (%.1f px off)." % err)
    cam, _ = anchor(img, cam, prof)
    if cam.centre[2] < .5:
        raise CalibrationError("Found something, but the camera would be below the table.")
    return cam, err


TURNS = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}


def find(frames, prof, turns=((0, False), (90, False), (270, False), (0, True), (90, True), (270, True))):
    """Find the table without knowing where the camera is: behind a goal, above, beside the table or at a corner,
    also turned on its side. The table is symmetrical, so upside down needs no turn.
    -> Camera, error, degrees to turn every picture clockwise, wide"""
    bg = np.median(np.stack(frames), 0).astype(np.uint8)
    some = frames[::max(1, len(frames) // 8)]
    first = found = None
    for turn, wide in turns:
        if found and (found[1] < .5 * bg.shape[0] / 1080 or not found[3]):
            break
        best = None
        # the median of all pictures is best; if somebody leaned over the table all the time, single pictures may do
        for k, f in enumerate([bg] + (some if not wide and turn == 0 or len(turns) == 1 else [])):
            if k > 1 and best is not None and k % 4 == 0:
                break
            try:
                cam, err = calibrate(cv2.rotate(f, TURNS[turn]) if turn else f, prof, wide)
            except CalibrationError as x:
                first = first or x
                continue
            if best is None or err < best[1]:
                best = (cam, err)
            if k == 0:
                break
        if best and (found is None or best[1] < found[1]):
            found = best + (turn, wide)
    if found:
        return found
    raise first
