"""Score, games and matches. The counters behind the goals are the official score; goals seen on
the table are checked against them, and fill in when a counter is outside the picture.

Formats: one game to 7, or best of 3 / best of 5 with games to 5, where the deciding game must be
won by 2 points with 8 as the maximum. White beads count games won ("sets").
"""
from collections import deque


class Match:
    UNUSED = 2                         # sure goals in a row without a bead moving: they play without counting
    MARK_WITHIN = 40.0                 # seconds players may take to move the bead after a goal

    def __init__(self, teams=("red", "blue")):
        self.teams = teams
        self.buf = {k: deque(maxlen=14) for k in teams}
        self.sbuf = {k: deque(maxlen=25) for k in teams}
        self.counter = {k: None for k in teams}              # what the beads show now
        self.sets_shown = {k: None for k in teams}
        self.seen = {k: 0 for k in teams}                    # goals seen on the table this game
        self.skipped = {k: 0 for k in teams}                 # sure goals in a row that nobody marked
        self.open = []                                       # goals seen but not marked on the counter yet
        self.games = []                                      # finished games of this match
        self.last_goal = None
        self.heard = []                                      # goals while the counter is not in use: they may start using it
        self.game_no, self.match_no, self.t0 = 1, 1, 0.0
        self.t_match = -1e9                                  # when the last new match was noticed
        self.events = []

    def score(self):
        """Best knowledge right now: the counter plus goals not marked yet, else goals seen."""
        o = {}
        for k in self.teams:
            c = self.counter[k]
            o[k] = self.seen[k] if c is None or self.skipped[k] >= self.UNUSED else c + sum(g["team"] == k and g["certain"] for g in self.open)
        return o

    def sets(self):
        """Games won in this match: the white beads if they can be read, else what we counted."""
        return {k: self.sets_shown[k] if self.sets_shown[k] is not None else
                sum(g["winner"] == k and g["match"] == self.match_no for g in self.games) for k in self.teams}

    def emit(self, t, kind, **k):
        self.events.append(dict(t=round(float(t), 1), kind=kind, source="counter", **k))

    def goal(self, e):
        """A goal event from Game. Returns True if the players had already moved a bead for it."""
        k = e["team"]
        if self.games and e["t"] < self.t0 and self.t0 - e["t"] < 60:
            # the winning goal: the counters were reset before the ball was seen again
            g = self.games[-1]
            if not g.get("last_added"):
                if not (g.get("guessed") and k == g["winner"]):
                    g["score"][k] = (g["score"][k] or 0) + 1
                g["last_added"] = True
                self._decide(g)
            return
        if e["kind"] == "GOAL":
            self.seen[k] += 1
        self.last_goal = (e["t"], k)
        for q in reversed(self.events[-6:]):                 # bead already moved before the serve?
            if q["kind"] == "point" and q["team"] == k and not q["seen"] and -3 < q["t"] - e["t"] < self.MARK_WITHIN:
                q.update(seen=True, rod=e.get("rod"), t=round(e["t"], 1))
                return True
        if self.counter[k] is not None and self.skipped[k] < self.UNUSED:
            self.open.append(dict(t=e["t"], team=k, rod=e.get("rod"), sure=e.get("sure", .5), certain=e["kind"] == "GOAL"))
        else:
            self.heard = [g for g in self.heard if e["t"] - g["t"] < self.MARK_WITHIN] + [dict(t=e["t"], team=k, rod=e.get("rod"))]

    def beads(self, t, read):
        """A reading from BeadReader.read()."""
        changed = []
        for r in read.values():
            k = r["team"]
            if r["fit"] < .65 or r["margin"] < .02:          # hand in front, or beads being moved
                continue
            self.buf[k].append(r["points"])
            if r["sets"] is not None:
                self.sbuf[k].append(r["sets"])
                v = max(set(self.sbuf[k]), key=list(self.sbuf[k]).count)
                between = self.sets_shown[k] is None or self.counter[k] == 0 or (self.games and t - self.games[-1]["t1"] < 90)
                if list(self.sbuf[k]).count(v) >= 20 and v != self.sets_shown[k] and between:      # only moved between games
                    a, self.sets_shown[k] = self.sets_shown[k], v
                    if a is not None:
                        self._set_bead(t, k, a, v)
            b = list(self.buf[k])
            v = max(set(b), key=b.count)
            if len(b) == 14 and b.count(v) >= 13 and v != self.counter[k]:
                changed.append((k, self.counter[k], v))
                self.counter[k] = v
        for k, a, b in changed:
            if a is None:
                self.emit(t, "counter found", team=k, points=b)
                continue
            self.skipped[k] = 0
            if b > a:
                self._marked(t, k, a, b)
            elif b == 0:
                self._reset(t, k, a)
            else:
                self.emit(t, "counter corrected", team=k, points=b, was=a)
        for g in [g for g in self.open if t - g["t"] > self.MARK_WITHIN]:
            self.open.remove(g)
            k = g["team"]
            if g["sure"] >= .95:
                self.skipped[k] += 1
                if self.skipped[k] < self.UNUSED:
                    self.emit(g["t"], "goal not marked on the counter", team=k)
                elif self.skipped[k] == self.UNUSED:
                    self.emit(t, "counter not in use", team=k, score=self.score())
            else:
                self.seen[k] -= g["certain"]
                self.emit(g["t"], "not counted by the players", team=k, sure=round(float(g["sure"]), 2))

    def _set_bead(self, t, k, a, b):
        """A white bead moved: up = this team won a game, back to the start = a new match begins."""
        if b > a:
            g = self.games[-1] if self.games and t - self.games[-1]["t1"] < 90 else None
            if g:
                g["winner"], g["by_bead"] = k, True
                self._decide(g)
            self.emit(t, "set point", team=k, sets=self.sets())
        elif b == 0 and t - self.t_match > 60:
            self.t_match = t
            self.match_no += 1
            self.emit(t, "new match")

    def _marked(self, t, k, a, b):
        """One or more beads moved: they stand for the latest goals of that team"""
        late = [g for g in self.open if g["team"] == k][-(b - a):]
        for i in range(b - a):
            g = late[i] if i < len(late) else None
            if g:
                self.open.remove(g)
            else:
                g = next((g for g in self.heard if g["team"] == k and 0 <= t - g["t"] < self.MARK_WITHIN), None)
            if g:
                self.heard = [q for q in self.heard if q["t"] != g["t"]]
            self.emit(g["t"] if g else t, "point", team=k, seen=bool(g), marked=round(float(t), 1), rod=g["rod"] if g else None,
                      score={q: self.counter[q] if self.counter[q] is not None else self.seen[q] for q in self.teams})

    def _reset(self, t, k, was):
        """A counter went to zero: the game is over. The last goal is often not marked before that."""
        quiet = not any(e["kind"] == "point" and e["t"] > self.t0 for e in self.events)
        if self.games and (t - self.t0 < 20 or t - self.t0 < 75 and quiet and self.games[-1].get("by") != k):   # the other team's counter of the same reset
            self.games[-1]["score"][k] = max(self.games[-1]["score"].get(k) or 0, was)
            self._decide(self.games[-1])
            return
        sc = {q: (was if q == k else self.counter[q] if self.counter[q] is not None else self.seen[q]) for q in self.teams}
        last = self.last_goal if self.last_goal and t - self.last_goal[0] < 120 and any(
            g["team"] == self.last_goal[1] and g["t"] == self.last_goal[0] for g in self.open) else None
        if last:
            sc[last[1]] += 1
        g = dict(no=self.game_no, match=self.match_no, t0=self.t0, t1=t, score=sc, last_added=bool(last), by=k)
        self.games.append(g)
        self._decide(g)
        self.open, self.last_goal = [], None
        self.seen = {q: 0 for q in self.teams}
        self.game_no, self.t0 = self.game_no + 1, t
        self.emit(t, "game over", number=g["no"], score=g["score"], winner=g["winner"])

    def _decide(self, g):
        a, b = self.teams
        sa, sb = g["score"][a] or 0, g["score"][b] or 0
        if not g.get("by_bead"):
            g["winner"] = None if sa == sb else a if sa > sb else b
        if g["winner"] and g["score"][g["winner"]] == 4 and min(sa, sb) < 4:
            g["score"][g["winner"]], g["guessed"] = 5, True  # nobody wins with 4: the last goal was not marked before the reset
        g["format"] = "to 7" if max(sa, sb) == 7 and abs(sa - sb) != 2 or min(sa, sb) == 6 and max(sa, sb) == 7 and not len(self.games) > 2 else "to 5"
        for e in self.events[-12:]:                          # keep the event that announced it up to date
            if e["kind"] == "game over" and e["number"] == g["no"]:
                e["winner"] = g["winner"]

    def finish(self, t):
        """Turn the finished games into matches: white beads back to the start means a new match."""
        return dict(games=self.games, score=self.score(), sets=self.sets(), counter=self.counter, shown=self.sets_shown)
