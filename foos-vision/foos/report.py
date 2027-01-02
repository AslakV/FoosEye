"""The report after a game, a match or a whole recording: text, data, and a picture with the numbers of every rod."""
import cv2
import numpy as np
from .playtime import playing, within, without
from .stats import HITS, STYLES, GRIPS, LANES, inside, rods, teams
from . import value

RED, BLUE = (80, 80, 255), (255, 160, 70)
ORDER = ("goalkeeper", "2-rod", "5-rod", "3-rod")


def hit_name(e, style=True):
    """The type of the hit, with a ? when it was close to another one, and the style if it was a special one"""
    v = [e["hit"] + ("?" if e.get("hit_sure", 1) < .5 else "")] if e.get("hit") else []
    return ", ".join(v + ([e["style"]] if style and e.get("style") else []))


def clock(t):
    return "%d:%02d:%02d" % (t // 3600, t % 3600 // 60, t % 60) if t >= 3600 else "%d:%02d" % (t // 60, t % 60)


def spans(m):
    """The time that counts in a match: from every kick-off to the last goal of that game."""
    return [(g["t0"] - .5, g["t1"] + 1.5) for g in m["games"]]


def result(m):
    a, b = m["won"]["red"], m["won"]["blue"]
    s = "red %d - %d blue in games" % (a, b)
    if m["done"] and m["games"] and not m["games"][-1]["done"]:
        return s + " (the recording ended during a game)"
    return s if a == b or not m["done"] else s + ", won by " + ("red" if a > b else "blue")


def points(g):
    if not g["score"]:
        return "not finished"
    return "red %s - %s blue" % tuple("?" if g["score"][k] is None else g["score"][k] for k in ("red", "blue"))


def text_for(se, where, data):
    """The tables for one part of the recording"""
    R, T = data["rods"], data["teams"]
    R = sorted(R, key=lambda r: (r["team"] == "blue", ORDER.index(r["name"])))
    pc = lambda v: "-" if v is None else "%d%%" % v
    dash = lambda v: "-" if v is None else v
    L = ["%-5s %-11s %11s %6s %14s %14s %7s %8s %8s %8s %6s %7s %6s" % (
        "team", "rod", "had ball", "share", "passes ok", "goals/shots", "stopped", "passes", "catches", "balls", "over", "wait", "top"),
        "%-5s %-11s %11s %6s %14s %14s %7s %8s %8s %8s %6s %7s %6s" % ("", "", "", "", "", "", "shots", "caught", "easy/hard", "lost", "12 s", "shot s", "km/h*")]
    for r in R:
        L.append("%-5s %-11s %11s %6s %14s %14s %7d %8d %8s %8d %6d %7s %6s" % (
            r["team"], r["name"], clock(r["possession_s"]), pc(r["possession_share"]), "%d/%d %4s" % (r["passes_ok"], r["passes"], pc(r["pass_success"])),
            "%d/%d %4s" % (r["goals"], r["shots"], pc(r["shot_success"])), r["shots_stopped"], r["passes_caught"],
            "%d/%d" % (r["easy_catches"], r["hard_catches"]), r["balls_lost"], r["over_12_s"], dash(r["wait_before_shot"]), dash(r["top_speed_kmh"])))
    for tm in ("red", "blue"):
        q = T[tm]
        L.append("%-5s %-11s %11s %6s %14s %14s   stopped %d of %d shots on goal (%s)" % (
            tm, "ALL", clock(q["possession_s"]), pc(q["possession_share"]), "%d/%d" % (q["passes_ok"], q["passes"]), "%d/%d" % (q["goals"], q["shots"]),
            q["saves"], q["saves"] + sum(r["goals"] for r in R if r["team"] != tm), pc(q["save_success"])))
    L += timing(data.get("time")) + value.text(data["earned"])
    wide = [max(len(h), 5) + 2 for h in HITS + ("not seen",)]
    row = lambda v: "".join("%*s" % q for q in zip(wide, v))
    for title, key, n in (("HOW THE BALL WAS HIT: SHOTS", "shot_types", "shots"), ("HOW THE BALL WAS HIT: PASSES", "pass_types", "passes")):
        L += ["", title, "%-5s %-11s %5s |" % ("team", "rod", "all") + row(HITS + ("not seen",)) + (" | grip:%7s %5s %6s %9s" % (GRIPS + ("not seen",)) if n == "shots" else " |%14s %14s %13s" % ("wall passes ok", "lane passes ok", "stick wall ok"))]
        for r in R:
            if r[n]:
                g, w = r["grips"], r["lanes"]
                L.append("%-5s %-11s %5d |" % (r["team"], r["name"], r[n]) + row(r[key].values()) + (
                    " |      %7s %5s %6s %9s" % (tuple(g.values()) if g else ("-",) * 4) if n == "shots" else
                    " |%14s %14s %13s" % tuple("%d/%d" % tuple(w[v]) if w and w[v][1] else "-" for v in LANES)))
    L += ["", "STYLE OF THE SHOTS (goals/shots)", "%-5s %-11s %5s |" % ("team", "rod", "all") + "".join("%*s" % (max(len(s), 5) + 2, s) for s in STYLES) + "   none"]
    for r in R:
        if any(v[1] for v in r["styles"].values()):
            L.append("%-5s %-11s %5d |" % (r["team"], r["name"], r["shots"]) + "".join("%*s" % (max(len(s), 5) + 2, "%d/%d" % tuple(r["styles"][s]) if r["styles"][s][1] else "-") for s in STYLES) + "%7s" % ("%d/%d" % tuple(r["no_style"]) if r["no_style"][1] else "-"))
    L += ["", "SECTIONS OF THE GOAL (1 = post nearest to the attacking player, 3 = centre, 5 = far post)",
          "%-5s %-11s   shots aimed at 1 / 2 / 3 / 4 / 5     goals in 1 / 2 / 3 / 4 / 5" % ("team", "rod")]
    for r in R:
        if any(r["aimed_at"] + r["goals_in"]):
            L.append("%-5s %-11s   %s     %s" % (r["team"], r["name"], " / ".join("%4d" % v for v in r["aimed_at"]), " / ".join("%3d" % v for v in r["goals_in"])))
    L += ["", "GOALS", "%8s %-5s %-20s %7s %-8s %-18s %6s  %s" % ("time", "team", "rod", "section", "grip", "hit", "km/h*", "touched on the way")]
    for e in data["goals"]:
        L.append("%8s %-5s %-20s %7s %-8s %-18s %6s  %s" % (
            clock(e["t"]), e["team"], "?" if e["rod"] is None else ("own goal " + se.tr.team[se.game.side[e["rod"]]] + " " if e.get("own_goal") else "") + se.game.names[e["rod"]], e.get("section") or "?",
            e.get("grip") or "?", hit_name(e) or "?", "%.0f" % e["speed_kmh"] if e.get("speed_kmh") else "?",
            "only seen on the counter" if e.get("from_counter") else "only known from the kick-off" if e.get("from_kick_off") and not e.get("path") else ", ".join(e.get("via") or []) or "-"))
    return L


def played(se, where):
    """Events and holds without those of a pause: a ball that is put down for the kick-off is no "loose ball". -> events, holds, pauses"""
    if not hasattr(se, "line"):
        return list(se.log), list(se.game.holds), []
    P = [p for a, b in where for p in se.pauses(max(a, se.begin or 0), min(b, se.last["t"]) if se.last else b)]
    return (*without(list(se.log), list(se.game.holds), P), P)


def balance(se, where, P):
    """How long was it, how long was the ball in play, and how often was it seen then?"""
    if not hasattr(se, "line"):
        return None
    t, seen, *_ = se.line.lines()
    W = [(max(a, se.begin or 0), min(b, se.last["t"]) if se.last else b) for a, b in where]
    W = [(a, b) for a, b in W if b > a]
    G = [g for a, b in W for g in playing([p for p in P if a <= p[0] < b], a, b)]
    on = within(t, G)
    out = dict(seconds=round(sum(b - a for a, b in W), 1), in_play=round(sum(b - a for a, b in G), 1), seen=round(100 * float(seen[on].mean()), 1) if on.any() else None, why={})
    for a, b, w in P:
        q = out["why"].setdefault(w, [0, 0.0])
        q[0], q[1] = q[0] + 1, round(q[1] + b - a, 1)
    return out


WHY = dict(goal="after a goal", waiting="ball ready, not played yet", **{"break": "off the table or stopped", "no hands": "nobody at the rods", "ball away": "ball away"})


def timing(q):
    """The balance in words"""
    if not q or not q["seconds"]:
        return []
    L = ["", "IN PLAY %s of %s (%d%%)%s" % (clock(q["in_play"]), clock(q["seconds"]), round(100 * q["in_play"] / q["seconds"]), "" if q["seen"] is None else ", the ball was seen in %.0f%% of these pictures" % q["seen"])]
    if q["why"]:
        L.append("pauses, not counted above: " + ", ".join("%s %dx (%s)" % (WHY[k], n, clock(s)) for k, (n, s) in sorted(q["why"].items(), key=lambda v: -v[1][1])))
    return L


def part(se, where):
    """Numbers for a list of (from, to)"""
    E, H, P = played(se, where)
    R = rods(E, H, se.game, where)
    G = [{k: v for k, v in e.items() if k not in ("score", "side")} for e in sorted(se.log, key=lambda e: e["t"])
         if e["kind"] == "GOAL" and inside(e["t"], where) and e.get("counted") is not False]
    B = value.balls(se.game.holds, se.log, se.game, where)
    return dict(rods=R, teams=teams(se.log, R, se.game, where), goals=G, earned=value.rate(B), balls=value.words(B), time=balance(se, where, P))


def match_report(se, m):
    """-> text, data for one match"""
    d = part(se, spans(m))
    E, H, _ = played(se, spans(m))
    of = lambda g: value.rate(value.balls(se.game.holds, se.log, se.game, [(g["t0"] - .5, g["t1"] + 1.5)]))
    d.update(no=m["no"], start=round(m["t0"], 1), end=round(m["t1"], 1), from_start=m["from_start"], done=m["done"], games_won=m["won"],
             games=[dict(no=g["no"], start=round(g["t0"], 1), end=round(g["t1"], 1), done=g["done"], score=g["score"], winner=g["winner"],
                         earned=of(g), rods=rods(E, H, se.game, [(g["t0"] - .5, g["t1"] + 1.5)])) for g in m["games"]])
    L = ["MATCH %d   %s to %s   %s" % (m["no"], clock(m["t0"]), clock(m["t1"]), result(m))]
    if not m["from_start"]:
        L.append("(it was already running when the recording began)")
    for g in m["games"]:
        L.append("  game %d  %s to %s  %s" % (g["no"], clock(g["t0"]), clock(g["t1"]), points(g)))
    return "\n".join(L + [""] + text_for(se, spans(m), d)), d


def summary(se, t):
    """Everything: all matches, and what was only practice. -> text, data"""
    out, data = [], dict(seconds=round(t, 1), matches=[], practice=None)
    for m in se.matches:
        a, d = match_report(se, m)
        out.append(a)
        data["matches"].append(d)
    idle = [(p["t0"], p["t1"]) for p in se.parts if p["kind"] != "match"]
    long = sum(b - a for a, b in idle)
    if long > 30:
        d = part(se, idle)
        n = sum(r["shots"] + r["passes"] for r in d["rods"])
        data["practice"] = dict(d, parts=idle)
        L = ["PRACTICE (or play without counting)   " + ", ".join("%s to %s" % (clock(a), clock(b)) for a, b in idle)]
        out.append("\n".join(L + ([""] + text_for(se, idle, d) if n else ["nobody played"])))
    out.append("* at least: at 30 pictures per second a hard shot is only seen once or twice")
    return ("\n\n" + "=" * 130 + "\n\n").join(out), data


COLUMNS = ("rod", "team", "name", "possession_s", "possession_share", "times_in_control", "longest_s", "over_12_s", "passes", "passes_ok", "pass_success", "wait_before_pass",
           "shots", "goals", "saved", "blocked", "off", "shot_success", "wait_before_shot", "top_speed_kmh", "shots_stopped", "passes_caught", "easy_catches", "hard_catches", "balls_lost")


def table(data):
    """Rows for a spreadsheet: every rod in every match and every game"""
    head = ["match", "game"] + list(COLUMNS[1:]) + ["shots_" + h.replace(" ", "_") for h in HITS] + ["shots_" + h.replace(" ", "_") for h in STYLES] + ["shots_" + g for g in GRIPS] + ["goals_section_%d" % i for i in range(1, 6)] + ["wall_passes_ok", "wall_passes", "lane_passes_ok", "lane_passes", "stick_wall_ok", "stick_wall"]
    rows = [head]

    def add(a, b, R):
        for r in sorted(R, key=lambda r: (r["team"] == "blue", ORDER.index(r["name"]))):
            g = r["grips"] or {}
            rows.append([a, b] + [r[k] for k in COLUMNS[1:]] + [r["shot_types"][h] for h in HITS] + [r["styles"][h][1] for h in STYLES] + [g.get(k, "") for k in GRIPS] + r["goals_in"] + [
                v for k in LANES for v in (r["lanes"][k] if r["lanes"] else ("", ""))])
    for m in data["matches"]:
        add(m["no"], "all", m["rods"])
        for g in m["games"]:
            add(m["no"], g["no"], g["rods"])
    if data["practice"]:
        add("practice", "", data["practice"]["rods"])
    return rows


# ---------------------------------------------------------------- picture
def rod_sheet(d, title, sub=""):
    """One card per rod, red on the left, blue on the right."""
    W, H, top, ch, bw = 1500, 1070, 150, 220, 735
    o = np.full((H, W, 3), 26, np.uint8)

    def put(s, x, y, z=.5, c=(225, 225, 225), th=1, right=False, mid=False):
        s = str(s)
        w = cv2.getTextSize(s, 0, z, th)[0][0]
        cv2.putText(o, s, (int(x - w if right else x - w / 2 if mid else x), int(y)), 0, z, c, th, cv2.LINE_AA)

    def bar(x, y, w, a, n, c):
        """a of n as a filled bar"""
        cv2.rectangle(o, (x, y), (x + w, y + 9), (62, 62, 62), -1)
        if n and a:
            cv2.rectangle(o, (x, y), (x + max(int(w * a / n), 2), y + 9), c, -1)
    put(title, 30, 48, 1.0, (255, 255, 255), 2)
    put(sub, 30, 80, .55, (170, 170, 170))
    grey = (150, 150, 150)
    for side, tm in enumerate(("red", "blue")):
        c, x0, q = (RED, BLUE)[side], 15 + side * (bw + 5), d["teams"][tm]
        put(tm.upper(), x0 + 15, 128, .9, c, 2)
        put("%d goals from %d shots     passes %d of %d     had the ball %d%%     stopped %s of the shots on goal" % (
            q["goals"], q["shots"], q["passes_ok"], q["passes"], q["possession_share"], "-" if q["save_success"] is None else "%d%%" % q["save_success"]), x0 + 118, 126, .43, (190, 190, 190))
        for k, name in enumerate(ORDER):
            r = next(r for r in d["rods"] if r["team"] == tm and r["name"] == name)
            y = top + k * (ch + 8)
            cv2.rectangle(o, (x0, y), (x0 + bw - 5, y + ch), (40, 40, 40), -1)
            cv2.rectangle(o, (x0, y), (x0 + 6, y + ch), c, -1)
            put(name, x0 + 22, y + 32, .8, (255, 255, 255), 2)
            # ball
            put("had the ball", x0 + 22, y + 62, .42, grey)
            put(clock(r["possession_s"]), x0 + 22, y + 92, .85, (255, 255, 255), 2)
            put("%d%% of the time" % r["possession_share"], x0 + 22, y + 114, .42)
            put("%d times, longest %.0f s" % (r["times_in_control"], r["longest_s"]), x0 + 22, y + 136, .42)
            if r["over_12_s"]:
                put("%d time%s over 12 s" % (r["over_12_s"], "" if r["over_12_s"] == 1 else "s"), x0 + 22, y + 158, .42, (90, 200, 255))
            # shots
            x = x0 + 200
            put("goals / shots", x, y + 28, .42, grey)
            put("%d / %d" % (r["goals"], r["shots"]), x, y + 58, .85, (255, 255, 255), 2)
            put("" if r["shot_success"] is None else "%d%%" % r["shot_success"], x + 150, y + 58, .6, c, 1, right=True)
            bar(x, y + 68, 150, r["goals"], r["shots"], c)
            if r["shots"]:
                put("%d saved, %d blocked, %d off" % (r["saved"], r["blocked"], r["off"]), x, y + 97, .4)
                put(", ".join((["waited %s s" % r["wait_before_shot"]] if r["wait_before_shot"] is not None else []) + (["top %d km/h" % r["top_speed_kmh"]] if r["top_speed_kmh"] else [])), x, y + 117, .4)
            used = sorted((k for k in STYLES if r["styles"][k][1]), key=lambda k: -r["styles"][k][1])
            if name == "3-rod":                              # there is nobody in front of it to pass to
                put("style: goals / shots", x, y + 142, .42, grey)
                rest = r["no_style"]
                for i, (k, (g, n)) in enumerate([(k, r["styles"][k]) for k in used[:4 if rest[1] else 5]] + ([("none", rest)] if rest[1] else [])):
                    yy = y + 159 + 14 * i
                    put(k, x, yy, .4)
                    bar(x + 70, yy - 8, 40, g, n, c)
                    put("%d/%d" % (g, n), x + 116, yy, .4)
            else:
                put("passes that arrived", x, y + 137, .42, grey)
                put("%d / %d" % (r["passes_ok"], r["passes"]), x, y + 162, .7, (255, 255, 255), 2)
                put("" if r["pass_success"] is None else "%d%%" % r["pass_success"], x + 150, y + 162, .55, c, 1, right=True)
                bar(x, y + 170, 150, r["passes_ok"], r["passes"], c)
            for i, w in enumerate((("wall", "lane"), ("stick wall",)) if r["lanes"] else ()):       # a stick wall pass is also a wall or a lane pass
                put("   ".join("%s %d/%d" % ((v,) + tuple(r["lanes"][v])) for v in w if r["lanes"][v][1]), x, y + 195 + 16 * i, .42)
            # how: the types that occurred, most frequent first
            x = x0 + 385
            put("hit: goals / shots", x, y + 28, .42, grey)
            big = max(list(r["shot_types"].values()) + [1])
            seen = sorted((h for h in HITS if r["shot_types"][h]), key=lambda h: -r["shot_types"][h]) + (["not seen"] if r["shot_types"]["not seen"] else [])
            for i, h in enumerate(seen):
                n, g = r["shot_types"][h], r["goals_by_type"][h]
                yy = y + 48 + 16 * i
                put(h, x, yy, .4)
                cv2.rectangle(o, (x + 70, yy - 9), (x + 70 + int(62 * n / big), yy), (105, 105, 105), -1)
                if g:
                    cv2.rectangle(o, (x + 70, yy - 9), (x + 70 + int(62 * g / big), yy), c, -1)
                put("%d/%d" % (g, n), x + 140, yy, .4)
            y1 = y + 55 + 16 * len(seen)
            s = "   ".join("%s %d" % (k, r["grips"][k]) for k in GRIPS if r["grips"] and r["grips"][k])
            if s:
                put("grip: " + s, x, y1, .4)
            if name != "3-rod" and used:
                for i in range(0, min(len(used), 4), 2):
                    put("   ".join("%s %d/%d" % ((k,) + tuple(r["styles"][k])) for k in used[i:i + 2]), x, y1 + 15 + 7 * i, .4)
            if any(r["goals_in"]):
                put("goals in", x, y + 193, .42, grey)
                put("section", x, y + 209, .42, grey)
                for i, n in enumerate(r["goals_in"]):
                    xx = x + 70 + i * 24
                    put(i + 1, xx + 11, y + 188, .36, (130, 130, 130), mid=True)
                    cv2.rectangle(o, (xx, y + 192), (xx + 22, y + 213), tuple(int(v * .6) for v in c) if n else (55, 55, 55), -1)
                    put(n or "", xx + 11, y + 208, .48, (255, 255, 255), mid=True)
            # defence
            x = x0 + 585
            put("defence", x, y + 28, .42, grey)
            for i, (s, v) in enumerate((("shots stopped", r["shots_stopped"]), ("passes caught", r["passes_caught"]), ("easy catches", r["easy_catches"]), ("hard catches", r["hard_catches"]), ("balls lost", r["balls_lost"]))):
                put(s, x, y + 54 + 24 * i, .42)
                put(v, x + 132, y + 54 + 24 * i, .5, (255, 255, 255), 1, right=True)
    return o


def match_sheet(se, m):
    _, d = match_report(se, m)
    g = "    ".join("%d) %s" % (g["no"], points(g).replace("red ", "").replace(" blue", "") if g["score"] else "running") for g in m["games"])
    return rod_sheet(d, "Match %d: %s" % (m["no"], result(m)), "%s to %s     games (red - blue):  %s" % (clock(m["t0"]), clock(m["t1"]), g))
