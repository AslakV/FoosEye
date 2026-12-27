"""Is this a match, or are they only practising?

Every goal, kick-off, bead and hand says a little about it. The points below are added up, and the most sensible
division of the whole recording into practice and match play is worked out again whenever something happens.
So a match is recognised a little later, but its start is then put back to the right kick-off.
"""
import numpy as np

# what speaks for a match (+) or for practice (-)
POINT = 4.0            # a goal was marked on the counter
KICK = 2.0             # after a goal the ball was put on the 5-rod of the team that conceded [4.1]
ELSEWHERE = -3.0       # after a goal it was put somewhere else
UNMARKED = -.8         # nobody marked the goal, although the counter is used
FORGOT = -3.0          # ... although this team marks nearly every goal
AGAIN = -1.2           # put on the 5-rod again although nothing had happened
BY_HAND = -.5          # put down by hand somewhere in the middle of play
GAME = 3.0             # counters set back after a complete game, or a white bead moved for it
ALONE = -.6            # 15 seconds of play with hands on the rods of only one team
# what it costs to begin or end a match at a certain moment
START_ZERO, START_READY, START_KICK, START_ANY = .5, 1.0, 4.0, 7.0      # ... READY: at a kick-off with everybody ready
READY = .5             # the ball lies at the centre man of a 5-rod and everybody is ready: seldom seen in practice
AGAIN_WITHIN = 60.0    # seconds: put on the same 5-rod again before any goal, everybody ready: that is the real start
END_GAME, END_ANY = 1.0, 5.0
BEGIN = 3.0            # the recording begins in the middle of a match (no surprise if the counters already show points)


def weigh(events):
    """What does every event say? -> list of (time, weight, price to start a match here, price to end it here)"""
    E = sorted(events, key=lambda e: e["t"])
    goals = [e for e in E if e["kind"] == "GOAL" and e.get("counted") is not False]
    points = [e for e in E if e["kind"] == "point"]
    overs = [e for e in E if e["kind"] == "game over"]
    used = len(points) > 0
    marked = {id(e): any(p["team"] == e["team"] and (p["t"] == round(e["t"], 1) or not p.get("seen") and 0 <= p["t"] - e["t"] < 30) for p in points) for e in goals}
    careful = {}
    for k in {e["team"] for e in goals}:                     # the winning goal is often not marked before the counters are set back
        q = [marked[id(e)] for e in goals if e["team"] == k and not any(0 <= o["t"] - e["t"] < 40 for o in overs)]
        careful[k] = len(q) >= 5 and np.mean(q) >= .75
    items = []
    zero, happened = -1e9, True                              # last time the counters were set back; something since the last kick-off?
    decided, shot = False, -99.0
    for e in E:
        k, t = e["kind"], e["t"]
        w, a, b = 0.0, START_ANY, END_GAME if decided else END_ANY
        if k == "GOAL" and e.get("counted") is not False:
            last = any(0 <= o["t"] - t < 40 for o in overs)
            own = 4 if e["side"] == "L" else 3               # the 5-rod of the team that conceded
            mark = marked[id(e)]
            put = e.get("kick_off_rod")
            if put != own and any(q["kind"] == "kick-off" and q.get("sure") and q["rod"] == own and 0 < q["put"] - t < 8 for q in E):
                put = own
            w = (POINT if mark else (FORGOT if careful[e["team"]] else UNMARKED) if used and not last else 0) + (
                0 if last or mark and put != own else KICK if put == own else ELSEWHERE)
            happened, decided = True, False
        elif k == "point" and not any(g["team"] == e["team"] and -1 <= e["t"] - g["t"] < 30 for g in goals):
            w, happened, decided = POINT, True, False
        elif k == "kick-off":
            w = READY * bool(e.get("sure")) if happened or t - shot < 25 else AGAIN      # after a shot it may well have been a goal that we missed
            a = START_ZERO if t - zero < 200 else START_KICK
            if "sure" in e:                                  # at the centre man for a second, the only ball, most hands on the rods?
                a = min(a, START_READY) if e["sure"] else max(a, 2.0)
            happened, decided = False, False
        elif k == "ball waiting" and (e.get("sure") or t - zero < 200 and not any(zero < e["t"] < t for e in points)):
            w = READY * bool(e.get("sure"))
            a = START_ZERO if t - zero < 200 else START_READY    # ball in the middle and everybody ready: about to begin
        elif k == "break":
            happened = True
        elif k == "shot":
            shot = t
            continue
        elif k == "hand in table" and not happened and t - shot > 10:
            w = BY_HAND
        elif k == "game over":
            sc = [v or 0 for v in e["score"].values()]
            w = GAME if max(sc) in (5, 6, 7, 8) and any(0 <= t - g["t"] < 60 for g in goals) else 0
            zero, happened, decided = t, True, True
        elif k in ("set point", "new match"):
            w = GAME / 2 if k == "set point" else 0
            zero, happened, decided = t, True, True
        else:
            continue
        items.append((t, w, a, b))
    return items


def last_game(e):
    """Was this the last game of its match? Only a game to 7 and the deciding game (up to 8) go beyond 5."""
    return e["kind"] == "game over" and max(v or 0 for v in e["score"].values()) >= 6


def borders(E):
    """Moments that separate two matches: white beads back to the start, a game that must have been the last one,
    or everybody left the table after a finished game."""
    out, done = [], False
    for e in E:
        if e["kind"] in ("game over", "GOAL", "point"):
            done = e["kind"] == "game over"
        if e["kind"] == "new match" or last_game(e) or e["kind"] == "table left" and done:
            out.append(e["t"] + (.6 if e["kind"] == "game over" else 0))      # the game itself still belongs to the match
    return out


def divide(events, t_end, alone=(), begin=0.0):
    """events: from Game and Match, in any order. alone: moments with hands of one team only (every 15 s).
    -> list of dict(kind='match' or 'practice', t0, t1)"""
    E = sorted(events, key=lambda e: e["t"])
    items = weigh(E)
    items += [(t, ALONE, START_ANY, END_ANY) for t in alone]
    items.sort(key=lambda i: i[0])
    running = any(e["kind"] == "counter found" and e["points"] and e["t"] < begin + 60 for e in E)
    M, P = [(0.0 if running else -BEGIN, None)], [(0.0, None)]                      # best sum so far: in a match, in practice
    for t, w, a, b in items:
        m, p = M[-1][0], P[-1][0]
        M.append((m + w, "m") if m + w >= p - a else (p - a, "p"))
        P.append((p, "p") if p >= m - b else (m - b, "m"))
    s, out, i = "m" if M[-1][0] > P[-1][0] else "p", [], len(items)
    end = t_end
    while i > 0:
        frm = (M if s == "m" else P)[i][1]
        if frm != s:
            out.append(dict(kind="match" if s == "m" else "practice", t0=items[i - 1][0], t1=end))
            end, s = items[i - 1][0], frm
        i -= 1
    out.append(dict(kind="match" if s == "m" else "practice", t0=begin, t1=end))
    return out[::-1]


def matches(events, t_end, alone=(), over=False, begin=0.0):
    """-> (list of matches, list of parts from divide()). A match has t0, t1, done, games and won (games won per team);
    a game has t0 (kick-off), t1 (last goal), done, score, winner. Between the games nothing is counted."""
    E = sorted(events, key=lambda e: e["t"])
    parts = divide(E, t_end, alone, begin)
    new = borders(E)
    # a little practice between two games is a break, not the end of the match
    joined = parts[:1]
    for p in parts[1:]:
        q = joined[-1]
        if len(joined) > 1 and p["kind"] == "match" and q["t1"] - q["t0"] < 200 and not any(q["t0"] - 60 < t <= p["t0"] + 2 for t in new):
            joined = joined[:-1]
            joined[-1] = dict(joined[-1], t1=p["t1"])
        else:
            joined.append(p)
    parts, out = joined, []
    for n, p in enumerate(parts):
        if p["kind"] != "match":
            continue
        cuts = [p["t0"]] + [t for t in new if p["t0"] + 20 < t < p["t1"]] + [p["t1"]]
        for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
            last_part = k == len(cuts) - 2 and n == len(parts) - 1
            m = _games([e for e in E if a - .5 <= e["t"] <= b], a, b, first=k == 0)
            if not any(e["kind"] in ("GOAL", "point") and a - .5 <= e["t"] <= b for e in E) and k < len(cuts) - 2:
                continue                                     # nothing happened before the counters were set back
            if not m["games"]:
                continue
            if a > begin:
                _real_start(m, E)
            need = max(m["won"].values())
            m["done"] = bool(not last_part or over or need >= 3 or m["games"][-1]["done"] and any(t > m["t1"] - 1 for t in new) or m["games"][-1]["done"] and t_end - m["games"][-1]["t1"] > 300)
            m["no"] = len(out) + 1
            m["from_start"] = a > begin
            out.append(m)
    return out, parts


def _real_start(m, E):
    """They shake hands, somebody plays about a little more, and then the ball is put there again: that is the start."""
    g = m["games"][0]
    goal = min([e["t"] for e in E if e["kind"] in ("GOAL", "point") and e["t"] > g["t0"]] + [g["t0"] + AGAIN_WITHIN])
    first = next((e for e in E if e["kind"] in ("kick-off", "ball waiting") and e["t"] == g["t0"]), None)
    for e in E:
        if first and e["kind"] in ("kick-off", "ball waiting") and e.get("sure") and e["rod"] == first["rod"] and g["t0"] < e["t"] < goal:
            m["t0"] = g["t0"] = e["t"]


def _games(E, a, b, first):
    G, t, W = [], a, [(q[0], q[1]) for q in weigh(E)]
    ends = [e for e in E if e["kind"] == "game over"]
    for i, o in enumerate(ends + [None]):
        stop = o["t"] if o else b
        kick = [e for e in E if e["kind"] in ("kick-off", "ball waiting") and t + (0 if i else -1) < e["played"] and e["t"] < stop]
        real = min([e["t"] for e in E if e["kind"] == "point" and e["t"] > t] + [stop])
        wrong = [e["t"] for e in E if e["kind"] == "GOAL" and t < e["t"] < real and dict(W).get(e["t"], 0) < 0]
        if wrong:                                            # they only played about until then
            t = wrong[-1]
        kick = [e for e in kick if t < e["t"] <= real]
        while len(kick) > 1 and not any(e["kind"] in ("shot", "GOAL", "break") and kick[0]["played"] < e["t"] < kick[1]["t"] for e in E):
            kick = kick[1:]                                  # put there again although nothing had happened: the last one counts
        play = [e["t"] for e in E if e["kind"] in ("pass", "pass lost", "shot", "GOAL", "point") and e["t"] > t + 1]
        t0 = a if i == 0 and first else kick[0]["t"] if kick else play[0] if play else None
        if t0 is None or t0 >= stop:
            t = stop
            continue
        goals = [e for e in E if e["kind"] in ("GOAL", "point") and t0 <= e["t"] <= stop + 1 and e.get("counted") is not False]
        if o:
            g = dict(t0=t0, t1=max([e["t"] for e in goals] + [t0]) if goals else stop, done=True, score=dict(o["score"]), winner=o["winner"])
        else:
            if not goals and stop - t0 < 30:
                continue
            g = dict(t0=t0, t1=stop, done=False, score=None, winner=None)
        g["no"] = len(G) + 1
        G.append(g)
        t = stop
    won = {k: sum(g["winner"] == k for g in G) for k in ("red", "blue")}
    return dict(t0=G[0]["t0"] if G else a, t1=G[-1]["t1"] if G else b, games=G, won=won)
