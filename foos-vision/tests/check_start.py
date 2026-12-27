"""When does a match start? 13 real starts from four videos, each with the practice (or the end of the match) before it.
The right kick-off was decided from the pictures. Uses the saved events, not the pictures.

  python tests/check_start.py
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos import phases


def main():
    D = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "starts.json"), encoding="utf-8"))
    good, extra, begin = 0, 0, phases.BEGIN
    clock = lambda t: "%d:%02d:%02d" % (t // 3600, t % 3600 // 60, t % 60)
    for q in D:
        phases.BEGIN = 1.5 if q["in_match"] else begin       # two pieces were cut out in the middle of a match
        M, _ = phases.matches(q["events"], q["end"], q["alone"], begin=q["begin"])
        t = [m["t0"] for m in M if m["from_start"]]
        hit = [v for v in t if q["put"] - 2 <= v <= q["played"] + 2]
        good, extra = good + bool(hit), extra + len(t) - len(hit)
        print("  %-15s kick-off %s to %s   found %-18s %s" % (q["video"], clock(q["put"]), clock(q["played"]), " ".join(map(clock, t)) or "-", "ok" if hit else "BAD"))
    print("%d of %d, %d wrong" % (good, len(D), extra))
    return len(D) - good + extra


if __name__ == "__main__":
    sys.exit(main() > 0)
