"""Regression test: run this after every change.

  python tests/check_accuracy.py path/to/testframes.tar

1. Is the table found in single pictures?   2. Are the rod angles right (hand-checked)?
3. How far are the feet from where the picture shows them? (each foot's own error learned from half of the pictures)
"""
import io, json, os, sys, tarfile
import cv2
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos.table import Camera, CalibrationError, calibrate, load_profile
from foos.tracker import THETAS, Tracker

NAMES = dict(a="2015 training", b="2019 DM stream", c="2025 webcam", d="2026 April, 60 fps", e="2026 December")


def main(tar):
    P = load_profile()
    T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "angles.json")))
    F = {}
    with tarfile.open(tar) as t:
        for m in t.getmembers():
            if m.name.endswith(".jpg"):
                F[os.path.basename(m.name)] = cv2.imdecode(np.frombuffer(t.extractfile(m).read(), np.uint8), 1)
    print("FINDING THE TABLE in one single picture (every 4th frame)")
    for k in "abcde":
        ok = n = 0
        for f in sorted(x for x in F if x[0] == k)[::4]:
            n += 1
            try:
                calibrate(F[f], P)
                ok += 1
            except CalibrationError:
                pass
        print("  %-20s %d of %d" % (NAMES[k], ok, n))
    print("ROD ANGLES, one picture at a time (no motion used)")
    groups = {}
    for f, p in T["cameras"].items():
        groups.setdefault((f[0],) + tuple(p), []).append(f)
    err, feet = {}, {}
    for g, fs in groups.items():
        lab = [q for q in T["labels"] if q["frame"] in fs]
        if not lab:
            continue
        im = [F[f] for f in fs]
        cam = Camera(g[1:], im[0].shape[1], im[0].shape[0])
        tr = Tracker(cam, P, im[:40], np.median(np.stack(im), 0).astype(np.uint8))
        tr.fine_tune(im[:80:2])
        for f in im[1::2]:                                   # not used for learning
            for r in tr.rods[1:7]:
                x, conf = tr._find_slide(f, r, None)
                a = float(THETAS[int((tr._angles(f, r, x) + r.prior).argmax())])
                if conf > 6 and abs(a) < .87:
                    feet.setdefault(g[0], []).extend(abs(b - o) * 1e3 for (b, clear), o in zip(tr._boots(f, r, x, a), r.foot) if clear > 8)
        for q in lab:
            r = tr.rods[q["rod"]]
            x, conf = tr._find_slide(F[q["frame"]], r, None)
            a = np.degrees(THETAS[int((tr._angles(F[q["frame"]], r, x) + r.prior).argmax())])
            d = lambda u, v: abs((u - v + 180) % 360 - 180)
            e = d(a, q["angle"])
            if q["angle2"] is not None:
                lo, hi = sorted((q["angle"], q["angle2"]))
                e = 0 if lo <= a <= hi else min(d(a, lo), d(a, hi))
            err.setdefault(g[0], []).append(e)
    for k in sorted(err):
        e = np.array(err[k])
        print("  %-20s %3d checked   within 20 deg: %3.0f%%   within 35 deg: %3.0f%%   backwards: %d   typical error %.0f deg" % (
            NAMES[k], len(e), 100 * (e < 20).mean(), 100 * (e < 35).mean(), (e > 120).sum(), np.median(e)))
    print("SIDEWAYS PLACE OF THE FEET, one picture at a time (a foot is 19 mm wide)")
    for k in sorted(feet):
        print("  %-20s %4d checked   typical error %.1f mm   85%% within %.1f mm" % (NAMES[k], len(feet[k]), np.median(feet[k]), np.percentile(feet[k], 85)))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join("..", "samples", "testframes.tar"))
