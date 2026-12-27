"""Are practice and matches told apart? Uses the events (not the pictures) of real recordings.

  python tests/check_match.py
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos.phases import matches


def main():
    D = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "matches.json"), encoding="utf-8"))
    bad = 0
    for q in D:
        M, parts = matches(q["events"], q["end"], q["alone"], over=True)
        got = [[p["kind"], round(p["t0"]), round(p["t1"])] for p in parts]
        games = [["%s-%s" % (g["score"]["red"], g["score"]["blue"]) for g in m["games"] if g["score"]] for m in M]
        ok = len(got) == len(q["parts"]) and all(a[0] == b[0] and abs(a[1] - b[1]) <= 3 for a, b in zip(got, q["parts"])) and games == q["games"]
        bad += not ok
        print("  %-42s %s  %s  games %s" % (q["name"], "ok " if ok else "BAD", " ".join("%s %d:%02d-%d:%02d" % (k, a // 60, a % 60, b // 60, b % 60) for k, a, b in got), games))
        if not ok:
            print("      expected", q["parts"], q["games"])
    print("%d of %d" % (len(D) - bad, len(D)))
    return bad


if __name__ == "__main__":
    sys.exit(main() > 0)
