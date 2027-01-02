"""What the 5-rod analysis says, in words and as a picture: one sheet for the defender (fiverod.py), one for the passer (passer.py)."""
import cv2
import numpy as np
from .fiverod import LATER, WAYS, WHY, ZONES
from .goalie import ENOUGH, SEE, in_points

ALL = WAYS + ("middle",)
SAND, GREY, WHITE, DARK = (78, 154, 211), (170, 160, 150), (243, 237, 230), (45, 38, 32)          # blue-green-red
CLOSES = ("closes the wall", "both open, narrow", "closes the lane", "both open, wide")


def _pc(v):
    return "%.0f%%" % (100 * v)


def _of(k, n):
    return _pc(k / n) if n else "-"


def tell_blocker(h):
    """The report about one defender as text"""
    o = ["DEFENCE WITH THE 5-ROD: %s" % h["name"], "The other 5-rod had the ball %d times against this player, %d seconds that count." % (h["holds"], h["seconds"])]
    if not h.get("open"):
        return "\n".join(o + ["Too little to say anything."])
    if not h["enough"]:
        o.append("Fewer than %d times: take all of this as a first guess." % ENOUGH)
    q = h.get("scores")
    if q:
        r, a = q["race"], q["adaption"]
        o += ["", "SCORES   (0 to 100, 50 = the average player. In brackets: with other holds it would have been in here)",
              "  Coverage        %s   the ways are closed %s of the time, ways that are used more count more. The best place to stand closes 52%%" % (in_points(q["cover"]), _pc(q["cover"]["raw"])),
              "  Hard to read    %s   knowing the habits gives a passer %.0f points more open way" % (in_points(q["random"]), 100 * q["random"]["raw"]),
              "  Total           %s   a passer who knows this player finds a way open %s of the time" % (in_points(q["total"]), _pc(q["total"]["raw"])),
              "  Race            " + ("too few passes to tell" if r["mm"] is None else "%+.0f mm with the ball 0.27 s after it began to run: %s" % (r["mm"], "goes with the ball." if max(h["race"].get("z", [0])) > 3 else "often goes the other way." if min(h["race"].get("z", [0])) < -3 else "not seen.")),
              "  Adaption        " + ("too few passes to tell" if a is None else "a way that got twice its share of the passes is then closed %+.0f points more. By luck alone up to %.0f: %s" % (
                  100 * a["closer"], 100 * a["chance"], "this player adapts." if a["seen"] and a["closer"] > 0 else "not seen (yet)."))]
    s = h["stopped"]
    o += ["", "WHAT WAS STOPPED", "  %d of %d passes stopped, %s (%s to %s). Usual is %s." % (s["stopped"], s["passes"], _of(s["stopped"], s["passes"]), _pc(s["low"]), _pc(s["high"]), _pc(s["usual"])),
          "  %-8s %7s %8s %7s %11s" % ("way", "passes", "stopped", "caught", "lost later")]
    o += ["  %-8s %7d %8s %7s %11s" % (w["way"], w["passes"], *(_of(w[k], w["passes"]) for k in ("stopped", "caught", "lost_later"))) for w in h["ways"]]
    if h["shots"]["shots"]:
        o.append("  Shots at goal past this 5-rod: %d, %d goals." % (h["shots"]["shots"], h["shots"]["goals"]))
    o += ["", "HOW OFTEN IS EACH WAY OPEN?   (range: with other holds it could have been this)"]
    o += ["  %-8s %4s  (%s to %s)  %s" % (q["way"], _pc(q["share"]), _pc(q["low"]), _pc(q["high"]), "#" * round(20 * q["share"])) for q in h["open"]]
    o += ["", "WHERE DOES THE OUTER MAN STAND?"]
    o += ["  %-18s %4s  (%s to %s)  %s" % (q["zone"], _pc(q["share"]), _pc(q["low"]), _pc(q["high"]), c) for q, c in zip(h["stands"], CLOSES)]
    o += ["", "AND WHEN?   (* = more than chance)", "  seconds   " + "".join("%8s" % w for w in WAYS) + "   times"]
    for w in h["when"]:
        if w["holds"]:
            o.append("  %2d - %2d   " % (w["start"], w["end"]) + "".join("%8s" % ("-" if v is None else _pc(v) + ("*" if u else " ")) for v, u in zip(w["share"], w["unusual"])) + "%8d" % w["holds"])
    m = h["moves"]
    o += ["", "HOW DOES THE ROD MOVE?", "  Stands still %s of the time, moves fast %s." % (_pc(m["still"]), _pc(m["fast"])),
          "  Goes from the wall to the lane or back %.0f times in 10 s%s." % (m["changes_per_10s"], ", half of the times after %.1f to %.1f s" % (m["stays"][0], m["stays"][2]) if m["stays"] else "")]
    o += ["", "WHAT TO LOOK FOR"]
    for q in h["reads"]:
        o += ["  %s" % q["signs"], "     -> %s: open %s (usually %s). Seen in %d holds." % (WAYS[q["spot"] - 1], _pc(q["open"]), _pc(q["usually"]), q["possessions"])]
    if not h["reads"]:
        o.append("  Not enough holds yet (%d are needed)." % ENOUGH)
    if h["reads_held"]:
        o.append("  Such signs, found in one half of the holds, held %s of the time in the other half (any way: %s)." % (_pc(h["reads_held"]), _pc(h["average"])))
    t = h.get("test")
    if t:
        o += ["", "HOW EASY TO READ?   (share of moments with an open way, on holds not used for learning)", "  any way                     %s" % _pc(t["any_spot"]),
              "  always the weakest way      %s" % _pc(t["same_spot"]), "  the widest hole seen        %s" % _pc(t["widest_hole"]), "  knowing the habits          %s" % _pc(t["habits"]),
              "  ... and waiting for the right moment  %s" % _pc(t["habits_best_moments"])]
    return "\n".join(o)


def tell_passer(h):
    """The report about one passer as text"""
    n, s = h["passes"], h["shots"]
    o = ["OFFENCE WITH THE 5-ROD: %s" % h["name"], "%d passes and %d shots at goal in %d holds. %d more balls rolled away or cannot be told." % (n, s["shots"], h["holds"], h["rolled_away"])]
    if n < 3:
        return "\n".join(o + ["Too little to say anything."])
    if not h["enough"]:
        o.append("Fewer than %d passes: take all of this as a first guess." % ENOUGH)
    said = {"caught": "caught by the own 3-rod", "5-rod": "stopped by the other 5-rod", "lost later": "past the 5-rod, but not caught"}
    o += ["", "WHAT BECOMES OF THE PASSES?   (range: with other passes it could have been this)"]
    o += ["  %-32s %3d  %4s  (%s to %s)   usual %s" % (said[q["end"]], q["times"], _pc(q["share"]), _pc(q["low"]), _pc(q["high"]), _pc(q["usual"])) for q in h["ends"]]
    o += ["", "WHICH WAYS, AND WHY DO THEY FAIL?", "  %-7s %6s  %-18s" % ("way", "passes", "caught") + "".join("%-10s" % v for v in ("already", "closed", "5-rod", "looked", "3-rod", "3-rod did", "cannot")),
          " " * 35 + "".join("%-10s" % v for v in ("closed", "too soon", "got there", "open", "not there", "not hold", "be told"))]
    for w in h["ways"]:
        g = "%s (%s to %s)" % (_of(w["caught"], w["passes"]), _pc(w["low"]), _pc(w["high"])) if w["passes"] else "-"
        o.append("  %-7s %6d  %-18s" % (w["way"], w["passes"], g) + "".join("%-10s" % (w["why"][k] or "-") for k in WHY + LATER))
    o += ["  Already closed = the way was closed at the time to decide (%.1f s before the ball ran). Closed too soon = it closed before the hit." % SEE,
          "  5-rod got there = open at the hit, then closed. Looked open = stopped, although the pictures show room. One pass can be judged wrong: look at the totals."]
    if s["shots"]:
        a, b = s["from_pass_place"], s["from_middle"]
        o += ["", "SHOTS AT GOAL FROM THE 5-ROD", "  %d shots, %d goals (%s to %s). From the passing place through the lane: %d, %d goals. From further in: %d, %d goals." % (
            s["shots"], s["goals"], _pc(s["low"]), _pc(s["high"]), a["shots"], a["goals"], b["shots"], b["goals"])]
    o += ["", "DOES THE PASSER READ THE OTHER 5-ROD?"]
    r, t = h["reading"], h["timing"]
    if "gain" not in r:
        o.append("  Too few passes against a defender that is known well enough (%d)." % r["passes"])
    else:
        o += ["  The chosen ways are open %+.0f points more often than any way at any moment (%.0f were possible)." % (100 * r["gain"], 100 * r["possible"]),
              "  Took the best of the three ways %d of %d times." % (r["best"], r["passes"])]
    if "usual" in t:
        o.append("  The line of the pass is open %s of the time. At the decision it was open in %s of the passes, at the hit in %s, when the ball got there in %s." % tuple(_pc(t[k]) for k in ("usual", "decision", "hit", "there")))
    w = h["when"]
    o += ["", "WHAT CAN A DEFENDER LEARN FROM THIS?", "  Passes after %.1f s (half of the passes between %.1f and %.1f s)%s." % (w["p50"], w["p25"], w["p75"], ", %d after more than 10 s" % h["too_late"] if h["too_late"] else ""),
          "  The last run of the ball starts %.0f cm from the side wall (half between %.0f and %.0f) and takes %.2f s." % tuple([34.8 + 100 * h["starts_at"][i] for i in (1, 0, 2)] + [h["run_up"]])]
    if "favourite" in h:
        k = h["favourite"]
        o.append("  Wall or lane: %s %s%s." % (k["way"], _pc(k["share"]), "" if k["sure"] else " (can be luck)"))
    if "again" in h:
        a = h["again"]
        o.append("  Same way twice in a row: %s (%s would be chance)%s." % (_pc(a["same"]), _pc(a["chance"]), "" if a["sure"] else ", no habit"))
    if h["tell"]:
        a = h["tell"]
        o.append("  Own 3-rod in the last 0.3 s before the hit: %+.0f mm on lane passes, %+.0f mm on wall passes. %s" % (a["lane"], a["wall"], "It starts before the hit on lane passes: a small sign, but only in the last 0.1 s." if a["seen"] else "It gives nothing away."))
    return "\n".join(o)


# ---------------------------------------------------------------------------------------------------- as a picture
def _canvas(h, title, sub):
    im = np.full((560, 900, 3), (23, 17, 13), np.uint8)

    def txt(s, x, y, z=.45, c=WHITE, t=1):
        cv2.putText(im, s, (int(x), int(y)), 0, z, c, t, cv2.LINE_AA)
    txt(title, 24, 38, .85, SAND, 2)
    txt(sub, 24, 62, .45, GREY)
    return im, txt


def _bar(im, x, y, w, v, c, lo=None, hi=None, h=12):
    at = lambda q: int(x + w * np.clip(q, 0, 1))
    cv2.rectangle(im, (x, y), (x + w, y + h), DARK, -1)
    cv2.rectangle(im, (x, y), (at(v), y + h), c, -1)
    if lo is not None:
        cv2.line(im, (at(lo), y + h // 2), (at(hi), y + h // 2), WHITE, 1, cv2.LINE_AA)


def sheet_blocker(h):
    im, txt = _canvas(h, "5-rod defence: " + h["name"], "%d times against the ball" % h["holds"])
    if not h.get("open"):
        return im
    x0, y0, cw, ch = 96, 100, 104, 40

    def cell(x, y, v, mark=False):
        a = float(np.clip((v - .2) / .7, 0, 1))
        cv2.rectangle(im, (x + 2, y + 2), (x + cw - 2, y + ch - 2), tuple(int(p + a * (q - p)) for p, q in zip((34, 27, 22), (110, 190, 70))), -1)
        txt(_pc(v) + ("*" if mark else ""), x + 32, y + 26, .55, WHITE if a < .75 else (15, 20, 15), 2 if mark else 1)
    txt("How often is it open?", x0, 84, .42, GREY)
    for i, w in enumerate(WAYS):
        txt(w, x0 + i * cw + 6, y0 + 8, .45)
        cell(x0 + i * cw, y0 + 14, h["open"][i]["share"])
    txt("always", 24, y0 + 40)
    y = y0 + 14 + ch + 8
    for q in h["when"]:
        if q["holds"] >= 3:
            txt("%d-%d s" % (q["start"], q["end"]), 24, y + 26)
            for i, v in enumerate(q["share"]):
                if v is not None:
                    cell(x0 + i * cw, y, v, q["unusual"][i])
            y += ch
    x = 450
    txt("Where does the outer man stand?", x, 84, .42, GREY)
    for i, q in enumerate(h["stands"]):
        txt(q["zone"], x, 112 + i * 30)
        _bar(im, x + 140, 102 + i * 30, 200, q["share"], SAND, q["low"], q["high"])
        txt(_pc(q["share"]), x + 352, 112 + i * 30)
    s = h["stopped"]
    txt("Passes stopped: %d of %d (%s, usual %s)" % (s["stopped"], s["passes"], _of(s["stopped"], s["passes"]), _pc(s["usual"])), x, 250)
    q = h.get("scores")
    txt("Scores  (50 = average)", x, 284, .42, GREY)
    if q:
        for i, (n, k) in enumerate((("Coverage", "cover"), ("Hard to read", "random"), ("Total", "total"))):
            yy, v = 308 + i * 36, q[k]
            txt(n, x, yy)
            if v["score"] is None:
                txt("-", x + 352, yy)
                continue
            at = lambda p: x + int(3.4 * p)
            cv2.rectangle(im, (x, yy + 6), (at(100), yy + 14), DARK, -1)
            cv2.rectangle(im, (at(v["low"]), yy + 6), (at(v["high"]), yy + 14), (95, 84, 74), -1)
            cv2.rectangle(im, (at(v["score"]) - 2, yy + 4), (at(v["score"]) + 2, yy + 16), SAND, -1)
            txt(str(v["score"]), x + 352, yy, .5, WHITE, 2)
    else:
        txt("too few times yet", x, 308)
    txt("What to look for", 24, 440, .6, SAND, 2)
    for i, q in enumerate(h["reads"]):
        txt("%s  ->  %s, open %s" % (q["signs"].replace(": ", " "), WAYS[q["spot"] - 1], _pc(q["open"])), 24, 470 + i * 28, .47)
    if not h["reads"]:
        txt("too few times yet", 24, 470, .47, GREY)
    return im


FAIL = ((85, 138, 47), (120, 104, 92), (150, 134, 120), (78, 154, 211), (90, 80, 72), (95, 120, 190), (130, 150, 205), (62, 54, 48))      # caught, then WHY and LATER in this order
SAID = ("Caught", "5-rod: already closed", "5-rod: closed just before the hit", "5-rod: got there after the hit", "5-rod: looked open", "Past it, own 3-rod not there", "Past it, 3-rod did not hold it", "Cannot be told")


def sheet_passer(h):
    n, s = h["passes"], h["shots"]
    im, txt = _canvas(h, "5-rod offence: " + h["name"], "%d passes, %d shots at goal (%d goals)" % (n, s["shots"], s["goals"]))
    if n < 3:
        return im
    x0, y0, cw, H = 24, 400, 110, 270
    top = max(q["passes"] for q in h["ways"]) or 1
    for i, q in enumerate(h["ways"]):
        x, y = x0 + i * cw, y0
        for k, c in zip([q["caught"]] + [q["why"][w] for w in WHY + LATER], FAIL):
            if k:
                d = H * k / top
                cv2.rectangle(im, (x + 6, int(y - d) + 2), (x + cw - 18, int(y)), c, -1)
                if d > 11:
                    txt(str(k), x + 42, y - d / 2 + 5, .42 if d > 16 else .36)
                y -= d
        txt(q["way"], x + 6, y0 + 20)
        txt(_of(q["caught"], q["passes"]), x + 22, y0 + 46, .65, (140, 200, 110), 2)
    txt("caught", x0 + 6, y0 + 64, .38, GREY)
    x = 490
    for i, (t, c) in enumerate(zip(SAID, FAIL)):
        cv2.rectangle(im, (x, 92 + i * 23), (x + 14, 106 + i * 23), c, -1)
        txt(t, x + 22, 104 + i * 23)
    y = 300
    for q, t in zip(h["ends"], ("Caught", "Stopped by the 5-rod", "Lost later")):
        txt("%s %s" % (t, _pc(q["share"])), x, y)
        txt("usual %s" % _pc(q["usual"]), x + 280, y, .4, GREY)
        _bar(im, x, y + 7, 360, q["share"], SAND, q["low"], q["high"], 8)
        y += 36
    w = h["when"]
    L = ["Passes after %.1f s, half between %.1f and %.1f s" % (w["p50"], w["p25"], w["p75"])]
    if "favourite" in h:
        L.append("Wall or lane: %s %s%s" % (h["favourite"]["way"], _pc(h["favourite"]["share"]), "" if h["favourite"]["sure"] else " (can be luck)"))
    if "gain" in h["reading"]:
        L.append("Reading: %+.0f points, %.0f were possible" % (100 * h["reading"]["gain"], 100 * h["reading"]["possible"]))
    if h["tell"] and h["tell"]["seen"]:
        L.append("The own 3-rod starts before the hit on lane passes")
    for i, t in enumerate(L):
        txt(t, x, y + 14 + i * 22)
    txt("Wall = the ball stays at the side wall. Lane = about 10 cm from it. One pass can be judged wrong: look at the totals.", 24, 535, .42, GREY)
    return im
