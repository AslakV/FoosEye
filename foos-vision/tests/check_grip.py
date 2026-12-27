"""Regression test for the grip (closed hand / open hand / snake). Run this after changing foos/grip.py.

  python tests/check_grip.py path/to/grips.tar

The tar holds pictures of the hand on the handle in the second before a shot or pass, with the grip a person saw.
Only the right hand (2-rod and 3-rod).
1. Single hands: what vote() says from the pictures before the hit alone. Most open hands cannot be seen that way.
2. Whole shots, named by a player: the pictures before and during the shot, and the other shots of the same rod.
"""
import collections, io, json, os, sys, tarfile
import cv2
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos.grip import opens, settle, vote


NAMES = ["closed", "open", "snake", "unclear", None]


def table(n, wrong):
    print("%-14s" % "a person saw" + "".join("%9s" % (k or "nothing") for k in NAMES) + "   <- the program")
    for k in ("closed", "open", "snake", None):
        if any(n[k, g] for g in NAMES):
            print("%-14s" % (k or "nobody") + "".join("%9d" % n[k, g] for g in NAMES))
    print("%d of %d" % (sum(v for (a, b), v in n.items() if a == b), sum(n.values())))
    print("\n".join(wrong), flush=True)


def main(tar):
    with tarfile.open(tar) as t:
        F = {m.name: t.extractfile(m).read() for m in t.getmembers()}
    im = lambda n, k: cv2.imdecode(np.frombuffer(F[n], np.uint8), k)
    n, wrong = collections.Counter(), []
    for q in json.loads(F["labels.json"]):
        crops = []
        for p in q["pictures"]:
            a = im(p["file"], 1)
            crops.append((a, p["edge"], p["out"], p["px"], im(p["scenery"], 0) > 127 if "scenery" in p else np.zeros(a.shape[:2], bool)))
        g = vote(crops)[0]
        n[q["grip"], g] += 1
        if g != q["grip"]:
            wrong.append("%s  a person saw: %s, the program: %s" % (q["pictures"][0]["file"][:-6], q["grip"] or "nobody", g or "nothing"))
    print("SINGLE HANDS")
    table(n, wrong)
    if "shots.json" not in F:
        return
    n, wrong = collections.Counter(), []
    for q in json.loads(F["shots.json"]):
        crop = {}
        for p in q["pictures"]:
            a = im(p["file"], 1)
            crop[p["file"]] = (a, p["edge"], p["out"], p["px"], im(p["scenery"], 0) > 127 if "scenery" in p else np.zeros(a.shape[:2], bool))
        v, before, during = ([crop[f] for f in q[w]] for w in ("vote", "before", "during"))
        g = vote(v)[0]
        g = settle(q["others_before"] + [(g, opens(before, during, q["thumb_low"], g))] + q["others_after"], q["thumb_low"])[len(q["others_before"])]
        n[q["grip"], g] += 1
        if g != q["grip"]:
            wrong.append("%s, rod %d, %.1f s  a person saw: %s, the program: %s" % (q["video"], q["rod"], q["t"], q["grip"], g or "nothing"))
    print("\nWHOLE SHOTS")
    table(n, wrong)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join("..", "samples", "grips.tar"))
