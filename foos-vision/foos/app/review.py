"""What is worth looking at after a game, for both teams: single moments with a clip, and what stands out in the numbers."""
from .. import value
from ..goalie import NAMES
from ..shooter import judge
from .overlay import RESULT, words

LIMIT = 15                                                   # seconds: more than this with one rod is noted
SPOT = ("the near post", "the near half", "the centre", "the far half", "the far post")
WHY = {"already closed": "The way was already closed when the shot was decided.", "closed before the hit": "It was open at the decision, but closed just before the hit.",
       "the goalie got there": "It was open when the ball began to run. The goalie got there in time.", "beside the goal": "It went beside the goal."}
OTHER = dict(red="blue", blue="red")


def speed(e):
    return "%.0f km/h" % e["speed_kmh"] if e.get("speed_kmh") else ""


def line(e, tb):
    """One event in a few words, for the list beside the picture"""
    n = lambda i: tb.names[i] if i is not None else ""
    k, r = e["kind"], n(e.get("rod"))
    if k == "GOAL":
        return "Goal from the %s%s%s" % (r or "table", "" if words(e) == "Shot" else ", " + words(e).lower(), ", " + speed(e) if speed(e) else "") + (", own goal" if e.get("own_goal") else "")
    if k == "shot":
        return "Shot from the %s%s%s, %s" % (r, "" if words(e) == "Shot" else ", " + words(e).lower(), ", " + speed(e) if speed(e) else "", RESULT.get(e.get("result"), "end not seen"))
    if k == "pass":
        return "Pass %s to %s%s" % (r, n(e.get("to")), ", " + e["lane"] if e.get("lane") else "")
    if k == "pass lost":
        return "Pass from the %s lost" % r
    if k == "loose ball caught":
        return "%s ball caught by the %s" % ("Hard" if e.get("level") == "hard" else "Loose", r)
    if k == "possession over 12 s":
        return "%s has the ball for more than 12 s" % r
    return {"kick-off": "Kick-off", "ball lost": "Ball lost by the %s" % r, "break": "Break", "match started": "Match started", "match over": "Match over",
            "game over": "Game over", "table left": "Everybody left the table"}.get(k, k)


def notes(log, scout, tb, t0, t1, shooting=False):
    """-> list of moments: dict(t, t0, t1 = the clip, kind, title, text, red, blue). red, blue: 1 = good for this team, -1 = something to work on"""
    E = sorted((e for e in list(log) if t0 <= e["t"] <= t1 and e.get("counted") is not False), key=lambda e: e["t"])
    out, name = [], lambda i: tb.names[i]

    def add(e, kind, title, text, good=None, bad=None, before=2.5, after=1.5):
        o = dict(t=e["t"], t0=max(e["t"] - before, t0), t1=min(e["t"] + after, t1), kind=kind, title=title, text=text, red=0, blue=0, rod=e.get("rod"), team=e.get("team"))
        for c, v in ((good, 1), (bad, -1)):
            if c:
                o[c] = v
        out.append(o)
    # the shots of the 3-rods, with the reason why they failed and what the goalie had left open
    seen = {}
    for m in scout.shooters(list(log)):
        for (p, G, j), r in zip(m.shots(), m.rows()):
            if t0 <= p.t0 + p.last <= t1:
                seen[(p.rod, round(p.t0 + p.last, 1))] = (j, r)

    def look(e):
        return next((v for (rod, t), v in seen.items() if rod == e.get("rod") and abs(t - e["t"]) < .8), (None, None))
    lost = None
    for e in E:
        k, c = e["kind"], e.get("team")
        if k == "GOAL":
            j, r = look(e)
            where = "Into %s%s." % (SPOT[e["section"] - 1], ", %s" % speed(e) if speed(e) else "") if e.get("section") else ""
            extra = "The ball had been lost by the %s just before." % name(lost["rod"]) if lost and lost.get("team") == OTHER.get(c) and lost.get("rod") is not None and 0 < e["t"] - lost["t"] < 4 else ""
            add(e, "goal", "Own goal" if e.get("own_goal") else "Goal from the %s" % (name(e["rod"]) if e.get("rod") is not None else "table"),
                " ".join(v for v in (words(e) + "." if words(e) != "Shot" else "", where, extra) if v), c, OTHER.get(c), 3)
        elif k == "shot" and e.get("result") != "goal" and not any(g["kind"] == "GOAL" and g.get("rod") == e["rod"] and abs(g["t"] - e["t"]) < 1.6 for g in E):
            j, r = look(e)
            text = [words(e) + "." if words(e) != "Shot" else "", speed(e) + "." if speed(e) else ""]
            if j and j["why"] in WHY:
                text.append(WHY[j["why"]])
            chance = r and r.get("best_open") not in (None, "") and r["best_open"] >= .75 and (r["open_expected"] or 0) < .5
            if chance:
                text.append("%s was open %.0f%% of the times it looked like this." % (NAMES[r["best_spot"] - 1][2:].capitalize(), 100 * r["best_open"]))
            res = RESULT.get(e.get("result"), "end not seen")
            stop = e.get("result") in ("saved", "blocked")
            add(e, "chance" if chance else "shot", "Shot from the %s, %s" % (name(e["rod"]), res), " ".join(v for v in text if v), OTHER.get(c) if stop else None, c if chance or j and j["why"] in ("already closed", "beside the goal") else None)
        elif k == "pass lost" and not shooting:
            by = "The %s got it." % name(e["by"]) if e.get("by") is not None else ""
            add(e, "pass", "Pass from the %s lost" % name(e["rod"]), " ".join(v for v in ((e["lane"].capitalize() + " pass.") if e.get("lane") else "", words(dict(e, kind="pass")) + "." if e.get("hit") else "", by) if v), OTHER.get(c), c)
        elif k == "loose ball caught" and e.get("level") == "hard" and not shooting:
            add(e, "catch", "Hard ball caught by the %s" % name(e["rod"]), "", c, None, 1.5, 1.5)
        if k in ("pass lost", "ball lost"):
            lost = e
    return out


def everything(se, tb, t0, t1, kind="match", match=None):
    """All notes for a saved game. What happened in a pause is no note: there a ball is only fetched and put down"""
    from ..playtime import without
    from ..report import inside, spans
    E, H = without([e for e in list(se.log) if t0 <= e["t"] <= t1], list(se.game.holds), se.pauses(t0, t1))
    out = notes(E, se.scout, tb, t0, t1, kind == "shooting")
    if kind != "shooting":
        out = sorted(out + long_ones(H, tb, t0, t1), key=lambda n: n["t"])
    if match:                                                # shots for fun between two games are not part of it
        out = [n for n in out if inside(n["t"], spans(match))]
    return out


def long_ones(holds, tb, t0, t1):
    """Every time a rod kept the ball too long"""
    return [dict(t=h["t0"] + LIMIT, t0=h["t0"] + LIMIT - 3, t1=min(h["t1"] + 1, h["t0"] + LIMIT + 6), kind="time", title="More than %d s with the %s" % (LIMIT, tb.names[h["rod"]]),
                 text="%.0f s in all." % (h["t1"] - h["t0"]), red=-1 if tb.rods[h["rod"]].team == "red" else 0, blue=-1 if tb.rods[h["rod"]].team == "blue" else 0, rod=h["rod"], team=tb.rods[h["rod"]].team)
            for h in list(holds) if t0 <= h["t0"] and h["t1"] <= t1 and h["t1"] - h["t0"] > LIMIT]


def summary(rep):
    """What stands out, for each team. rep: a Replay. Only things that happened often enough to mean something.
    -> dict(red=dict(good=[...], work=[...]), blue=...)"""
    R, out = rep.stats["rods"], {}
    n3 = [n for n in rep.notes if n.get("kind") in ("shot", "chance", "goal")]
    for c in ("red", "blue"):
        good, work, own = [], [], {r["name"]: r for r in R if r["team"] == c}
        a = own["3-rod"]
        if a["shots"] >= 5:
            (good if a["shot_success"] >= 45 else work if a["shot_success"] < 35 else good).append("3-rod: %d of %d shots were goals (%d%%)." % (a["goals"], a["shots"], a["shot_success"]))
        S = [n for n in n3 if n["team"] == c and n["rod"] in (2, 5) and n["kind"] != "goal"]
        shut = sum(WHY["already closed"] in n["text"] for n in S)
        if len(S) >= 5 and shut >= 3:
            work.append("%d of %d stopped 3-rod shots were already closed when the shot was decided." % (shut, len(S)))
        miss = sum(n["kind"] == "chance" for n in S)
        if miss >= 2:
            work.append("%d shots went to a closed place while another one was open." % miss)
        f = own["5-rod"]
        if f["passes"] >= 5:
            (good if f["pass_success"] >= 65 else work).append("5-rod: %d of %d passes arrived (%d%%)." % (f["passes_ok"], f["passes"], f["pass_success"]))
            L = {k: v for k, v in (f["lanes"] or {}).items() if v[1] >= 4}
            if len(L) >= 2:
                best, worst = max(L, key=lambda k: L[k][0] / L[k][1]), min(L, key=lambda k: L[k][0] / L[k][1])
                if L[best][0] / L[best][1] - L[worst][0] / L[worst][1] > .3:
                    good.append("The %s pass works best: %d of %d." % (best, *L[best]))
        G = [g for g in rep.stats["goals"] if g["team"] != c and g.get("section") and g.get("rod") in (2, 5)]
        if len(G) >= 3:
            k = max(range(1, 6), key=lambda i: sum(g["section"] == i for g in G))
            m = sum(g["section"] == k for g in G)
            if m >= 3 and m / len(G) > .4:
                work.append("%d of %d goals from the other 3-rod went into %s." % (m, len(G), SPOT[k - 1]))
        t = rep.stats["teams"][c]
        on = t["saves"] + sum(r["goals"] for r in R if r["team"] != c)
        if on >= 5:
            (good if t["save_success"] >= 60 else work).append("Defence: %d of %d shots on goal stopped (%d%%)." % (t["saves"], on, t["save_success"]))
        for r in rep.stats.get("earned", {}).get(c, []):
            if r["balls"] + r["faced"] >= 25 and abs(r["points"]) >= 1 and abs(r["points"]) > 1.3 * r["luck"]:
                (good if r["points"] > 0 else work).append("%s: %.2f goals %s than an average one with the same balls (%s with the ball, %s at stopping)." % (
                    r["name"], abs(r["points"]), "better" if r["points"] > 0 else "worse", value.signed(r["with_ball"]), value.signed(r["without_ball"])))
        quick = max((r["top_speed_kmh"] or 0) for r in own.values())
        if quick >= 25:
            good.append("Fastest shot: %d km/h." % quick)
        out[c] = dict(good=good, work=work)
    return out
