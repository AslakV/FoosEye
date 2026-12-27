"""Numbers for every rod, for any part of a recording (one game, one match, everything)."""
import numpy as np

HITS, STYLES = ("straight", "squared", "spray", "brush", "chip", "side"), ("pull", "push", "pull-push", "push-pull", "pull kick", "push kick", "tic-tac", "slingshot", "jump over", "bank")
LANES, GRIPS = ("wall", "lane", "stick wall"), ("closed", "open", "snake")
RIGHT_HAND = ("2-rod", "3-rod")                              # the grip only means something for the right hand


def inside(t, spans):
    return any(a <= t <= b for a, b in spans)


def _count(E, key, values):
    n = {v: sum(e.get(key) == v for e in E) for v in values}
    n["not seen"] = len(E) - sum(n.values())
    return n


def _avg(v):
    v = [x for x in v if x is not None]
    return round(float(np.mean(v)), 1) if v else None


def rods(events, holds, game, spans):
    """One dict per rod. events: Session.log, holds: Game.holds, spans: list of (from, to) in seconds."""
    E = [e for e in events if inside(e["t"], spans) and e.get("counted") is not False]
    shots, goals = [e for e in E if e["kind"] == "shot"], [e for e in E if e["kind"] == "GOAL"]
    for g in goals:                                          # a goal that was not noticed as a shot is one all the same
        if g["rod"] is not None and not g.get("own_goal") and not any(e["rod"] == g["rod"] and abs(e["t"] - g["t"]) < 1.6 and e["result"] == "goal" for e in shots):
            shots.append(dict(g, kind="shot", result="goal"))
    good, lost = [e for e in E if e["kind"] == "pass"], [e for e in E if e["kind"] == "pass lost"]
    catch, late = [e for e in E if e["kind"] == "loose ball caught"], [e for e in E if e["kind"] == "possession over 12 s"]
    T = {i: [] for i in range(8)}
    for h in holds:
        if inside(h["t0"], spans):
            T[h["rod"]].append(h["t1"] - h["t0"])
    everything = sum(sum(v) for v in T.values())
    out = []
    for i in range(8):
        S, P, L = [e for e in shots if e["rod"] == i], [e for e in good if e["rod"] == i], [e for e in lost if e["rod"] == i]
        n = {k: sum(e["result"] == k for e in S) for k in ("goal", "saved", "blocked")}
        other = len(S) - sum(n.values())
        G = [e for e in goals if e["rod"] == i and not e.get("own_goal")]
        Ps = P + L
        tops = [e["speed_kmh"] for e in S if e.get("speed_kmh")]
        out.append(dict(
            rod=i, name=game.names[i], team=game.team[game.side[i]],
            possession_s=round(sum(T[i]), 1), possession_share=round(100 * sum(T[i]) / everything) if everything else 0,
            times_in_control=len(T[i]), longest_s=round(max(T[i]), 1) if T[i] else 0, over_12_s=sum(e["rod"] == i for e in late),
            passes=len(Ps), passes_ok=len(P), pass_success=round(100 * len(P) / len(Ps)) if Ps else None,
            passes_to={game.names[k]: sum(e["to"] == k for e in P) for k in sorted({e["to"] for e in P})}, wait_before_pass=_avg([e.get("waited") for e in Ps]),
            shots=len(S), goals=n["goal"], saved=n["saved"], blocked=n["blocked"], off=other,
            shot_success=round(100 * n["goal"] / len(S)) if S else None, wait_before_shot=_avg([e.get("waited") for e in S]),
            top_speed_kmh=round(max(tops)) if tops else None,
            shot_types=_count(S, "hit", HITS), goals_by_type=_count([e for e in S if e["result"] == "goal"], "hit", HITS),
            pass_types=_count(Ps, "hit", HITS),
            styles={v: [sum(e.get("style") == v and (e["result"] == "goal" or not k) for e in S) for k in (1, 0)] for v in STYLES},             # goals, shots
            no_style=[sum(bool(e.get("hit")) and not e.get("style") and (e["result"] == "goal" or not k) for e in S) for k in (1, 0)],
            lanes={v: [sum(v in (e.get("lane"), e.get("style")) for e in q) for q in (P, Ps)] for v in LANES} if game.names[i] in ("5-rod", "2-rod") else None,      # arrived, tried
            grips=_count(S, "grip", GRIPS) if game.names[i] in RIGHT_HAND else None,
            goals_by_grip=_count([e for e in S if e["result"] == "goal"], "grip", GRIPS) if game.names[i] in RIGHT_HAND else None,
            aimed_at=[sum(e.get("section") == k for e in S) for k in range(1, 6)], goals_in=[sum(e.get("section") == k for e in G) for k in range(1, 6)],
            shots_stopped=sum(e.get("by") == i and e["result"] in ("saved", "blocked") for e in shots),
            passes_caught=sum(e.get("by") == i for e in lost),
            easy_catches=sum(e["rod"] == i and e["level"] == "easy" for e in catch), hard_catches=sum(e["rod"] == i and e["level"] == "hard" for e in catch),
            balls_lost=len(L) + sum(e["kind"] == "ball lost" and e["rod"] == i for e in E) + n["saved"] + n["blocked"] + other))
    return out


def teams(events, R, game, spans):
    """The same added up for each team, with how well the goal was defended."""
    G = [e for e in events if e["kind"] == "GOAL" and inside(e["t"], spans) and e.get("counted") is not False]
    out = {}
    for tm in ("red", "blue"):
        q, o = [r for r in R if r["team"] == tm], [r for r in R if r["team"] != tm]
        add = lambda k, z=q: sum(r[k] for r in z)
        on = add("goals", o) + add("saved", o)               # the other team's shots that had to be stopped
        out[tm] = dict(goals=sum(e["team"] == tm for e in G), shots=add("shots"), passes=add("passes"), passes_ok=add("passes_ok"),
                       possession_s=round(add("possession_s"), 1), possession_share=add("possession_share"),
                       shots_against=add("shots", o), saves=add("saved", o), save_success=round(100 * add("saved", o) / on) if on else None,
                       easy_catches=add("easy_catches"), hard_catches=add("hard_catches"))
    return out
