"""The compiled calculations (foos/fast.py) against the same ones in Python. Needs no video.

  python tests/check_fast.py
"""
import os, sys, time
import cv2
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos import fast
from foos.table import Camera, load_profile, rod_y
from foos.tracker import Ball, Tracker


def tracker(rng):
    """A tracker with rods and colours, but without a video"""
    tr = Tracker.__new__(Tracker)
    tr.prof, tr.cam = load_profile(), Camera([1.2, 0, 2.3, 0, 0, 0, .15, 2.2], 1280, 720)
    tr.ys = np.array([rod_y(i, tr.prof) for i in range(8)])
    tr.lamp, tr.shade, tr.band, tr.local_k = np.array([0, .1, 1.1]), .6, tr.ys + .02, 3
    tr.local = cv2.GaussianBlur(rng.uniform(60, 180, (240, 427, 3)).astype(np.float32), (0, 0), 25)
    tr._build_rods()
    for r in tr.rods:
        r.colour, r.shape = "red" if r.spec["side"] == "L" else "blue", None
        r.foot = rng.uniform(-.004, .004, len(r.off))
    z = np.load(os.path.join(os.path.dirname(fast.__file__), "look.npz"))
    tr.set_look({c: (z[c + "_mean"].astype(np.float32), z[c + "_sd"].astype(np.float32)) for c in ("red", "blue")})
    return tr


def main():
    if not fast.ON:
        print("The compiled part does not work on this computer. FoosEye runs without it, only slower.")
        return 0
    bad, rng = 0, np.random.default_rng(3)

    def check(name, ok, more=""):
        nonlocal bad
        bad += not ok
        print("  %-62s %s %s" % (name, "ok " if ok else "BAD", more))
    print("compiled calculations (%s)" % fast.KIND)
    tr = tracker(rng)
    im = cv2.GaussianBlur(rng.uniform(0, 255, (720, 1280, 3)).astype(np.float32), (0, 0), 6)
    im = np.clip((im - 127) * 9 + 110, 0, 255).astype(np.uint8)
    big, same, n, t = [], 0, 0, [0.0, 0.0]
    for r in tr.rods:
        for k in range(6):
            sl, th = float(rng.uniform(-r.max_slide, r.max_slide)), None if k < 3 else np.where(np.abs(np.arange(60) - rng.integers(5, 55)) < 6)[0]
            q = time.perf_counter()
            a = tr._angles(im, r, sl, x=tr._features(im, r, sl, th), th=th)      # with the points given, it is always Python
            t[0] += time.perf_counter() - q
            q = time.perf_counter()
            b = tr._angles(im, r, sl, th=th)
            t[1] += time.perf_counter() - q
            big.append(np.abs(a - b).max())
            same, n = same + (a.argmax() == b.argmax()), n + 1
    check("the angle of the rods", max(big) < .02 and same == n, "biggest difference %.4f, %.1f times as fast" % (max(big), t[0] / t[1]))
    lab, loc = rng.integers(90, 170, (270, 480, 3)).astype(np.uint8), rng.uniform(100, 140, (270, 480, 3)).astype(np.float32)
    mask = (rng.random((270, 480)) > .2).astype(np.uint8) * 255
    (y, m), (v, w) = Ball._yellow(lab, loc, mask), fast.yellow(lab, loc, mask)
    check("where something is yellow", np.abs(y - v).max() < 1e-4 and (m != w).mean() < 1e-4 and .02 < m.mean() < .9)
    a, b = cv2.resize(im, (160, 90), interpolation=cv2.INTER_AREA).astype(int), fast.smaller(im, 8).astype(int)
    check("a smaller picture", np.abs(a - b).max() <= 1)
    print("%d wrong" % bad)
    return bad


if __name__ == "__main__":
    sys.exit(main() > 0)
