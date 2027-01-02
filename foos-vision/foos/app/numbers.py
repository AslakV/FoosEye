"""Statistics for the screen: the rods, both teams, the goals, and the players: goalies, shooters, and both sides of the 5-rods."""
from .. import value
from ..report import balance, clock, inside, played
from ..stats import rods, teams
from .speed import aside, habits


def where(se, scope):
    """The time that counts: this game, this match, or everything since the start. -> [(from, to)], match"""
    now, m = se.last["t"] + 1, se.matches[-1] if se.matches and se.phase["kind"] in ("match", "over") else None
    if m is None or scope == "all":
        return [(-1, now)], m
    G = m["games"]
    if scope == "game" and G:
        g = G[-1]
        return [(g["t0"] - .5, g["t1"] + 1.5 if g["done"] else now)], m
    return [(g["t0"] - .5, (g["t1"] + 1.5) if g["done"] else now) for g in G] or [(m["t0"], now)], m


def count(se, tb, scope="match"):
    w, m = where(se, scope)
    log, holds = list(se.log), list(se.game.holds)
    E, H, P = played(se, w)
    R = rods(E, H, se.game, w)
    G = [e for e in log if e["kind"] == "GOAL" and inside(e["t"], w) and e.get("counted") is not False]
    S = [e for e in E if e["kind"] == "shot" and inside(e["t"], w)]
    B = value.balls(holds, log, se.game, w)
    return dict(earned=value.rate(B), worth=worth(B[-1]["players"] if B else "doubles"), scope=scope if m else "all", match=m and m["no"], rods=R, teams=teams(log, R, se.game, w), goals=[slim(e) for e in G], shots=[slim(e) for e in S],
                games=[dict(no=g["no"], score=g["score"], winner=g["winner"], done=g["done"]) for g in m["games"]] if m else [], sets=m["won"] if m else None, seconds=round(sum(b - max(a, 0) for a, b in w)), time=balance(se, w, P))


def worth(kind="doubles"):
    """What the ball is worth on each rod, and how often the team that has it there makes the next goal"""
    m = value.model(kind)
    p = value.next_goal(m.T)
    return {n: dict(value=round(float(m.v[u]), 3), next=round(float(p[u]), 3)) for n, u in value.UNIT.items()}


def slim(e):
    return {k: e.get(k) for k in ("t", "kind", "team", "rod", "result", "hit", "style", "grip", "speed_kmh", "section", "entry_cm", "waited", "by", "own_goal", "path") if e.get(k) is not None}


def compare(n):
    """Both teams side by side: [(name, red, blue, text of red, text of blue), ...]"""
    if not n or not n.get("teams"):
        return []
    A, R = n["teams"], n["rods"]
    of = lambda c: [r for r in R if r["team"] == c]
    pc = lambda a, b: round(100 * a / b) if b else None
    show = lambda v, u="": "-" if v is None else "%s%s" % (v, u)
    rows = []

    def add(name, f, text=show):
        a, b = f("red"), f("blue")
        rows.append((name, a, b, text(a), text(b)))
    add("Goals", lambda c: A[c]["goals"])
    add("Shots", lambda c: A[c]["shots"])
    add("Shots that were goals", lambda c: pc(sum(r["goals"] for r in of(c)), A[c]["shots"]), lambda v: show(v, "%"))
    add("Shots on goal stopped", lambda c: A[c]["save_success"], lambda v: show(v, "%"))
    add("Passes that arrived", lambda c: pc(A[c]["passes_ok"], A[c]["passes"]), lambda v: show(v, "%"))
    add("Time with the ball", lambda c: A[c]["possession_s"], lambda v: clock(v or 0))
    add("Loose balls caught", lambda c: A[c]["easy_catches"] + A[c]["hard_catches"])
    add("Fastest shot", lambda c: max([r["top_speed_kmh"] or 0 for r in of(c)]) or None, lambda v: show(v, " km/h"))
    return rows


def card(n):
    return dict(kind="stats", title="Match statistics" if n.get("match") else "Statistics", rows=compare(n))


PEOPLE = ("goalies", "shooters", "blockers", "passers")


def people(se, kept={}):
    """The players: everything that is known about them. Slow, so it is only worked out when somebody looks."""
    out, new, log = {k: [] for k in PEOPLE}, {}, list(se.log)
    men, (blockers, passers) = se.scout.shooters(log), se.scout.fives(log)
    for kind, L in zip(PEOPLE, (se.scout.all(), men, blockers, passers)):
        for q in L:
            k = (id(se), id(q), len(q.p), sum(bool(p.goal) for p in q.p), sum(getattr(p, "log", None) is not None for p in q.p))
            new[k] = kept.get(k)
            if new[k] is None:
                h = aside(habits, q)
                h.pop("test", None)
                new[k] = h
            out[kind].append(new[k])
    kept.clear()
    kept.update(new)
    return out
