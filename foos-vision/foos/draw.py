"""Overlay, top-down view and goal maps, to see what the program believes."""
import cv2
import numpy as np
from .report import hit_name
from .goalie import ENOUGH, NAMES

COL = {"red": (60, 60, 255), "blue": (255, 140, 40)}


def overlay(frame, tr, st):
    o, c, p = frame.copy(), tr.cam, tr.prof
    k = max(1, round(c.h / 720))

    def ln(P, col, t=1):
        cv2.polylines(o, [(c.project(np.asarray(P, float)) * 8).round().astype(np.int32)], False, col, t * k, cv2.LINE_AA, 3)
    x, y, W = p["field_width"] / 2, p["field_length"] / 2, p["wall_width"] / 2
    ln([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0), (-x, -y, 0)], (255, 255, 0))
    for r in tr.rods:
        col = COL[r.colour]
        ln([(-W, r.y, r.z), (W, r.y, r.z)], (0, 255, 255) if st["rods"][r.i]["hand"] else (160, 160, 160))
        for q, lean in zip(r.off, r.foot):
            X = r.slide + q
            if r.theta is None:
                a = c.project(np.array([X, r.y, r.z]))
                cv2.circle(o, (int(a[0]), int(a[1])), 6 * k, col, 2 * k, cv2.LINE_AA)
                continue
            s, co = np.sin(r.theta), np.cos(r.theta)
            f, h = p["foot_length"], p["head_length"]
            ln([(X + lean, r.y + r.forward * f * s, r.z - f * co), (X, r.y - r.forward * h * s, r.z + h * co)], col, 2)
            e = c.project(np.array([X + lean, r.y + r.forward * f * s, r.z - f * co]))
            cv2.circle(o, (int(e[0]), int(e[1])), 3 * k, (255, 255, 255), -1, cv2.LINE_AA)
    b = st["ball"]
    if b["seen"]:
        a = c.project(np.array([b["x"], b["y"], tr.ball.R]))
        r = tr.ball._radius_px(np.array([b["x"], b["y"]]))
        cv2.circle(o, (int(a[0]), int(a[1])), int(r * 1.5), (0, 255, 0), 2 * k, cv2.LINE_AA)
    if st["reach_in"]:
        cv2.putText(o, "HAND IN TABLE", (20 * k, 40 * k), 0, k, (0, 200, 255), 2 * k, cv2.LINE_AA)
    return o


def way(o, q, pt, k=1):
    """The way of the last shot or goal: line, a ring where it changed direction, a target where it went in."""
    if not q:
        return
    P = [pt(*p) for p in q["path"]]
    cv2.polylines(o, [np.array(P)], False, (20, 20, 20), 5 * k, cv2.LINE_AA)
    cv2.polylines(o, [np.array(P)], False, (120, 255, 255), 2 * k, cv2.LINE_AA)
    if q.get("roll"):                                        # rolled along with the foot before the hit
        cv2.polylines(o, [np.array([pt(*p) for p in q["roll"]])], False, (20, 20, 20), 4 * k, cv2.LINE_AA)
        cv2.polylines(o, [np.array([pt(*p) for p in q["roll"]])], False, (255, 190, 90), 2 * k, cv2.LINE_AA)
    cv2.drawMarker(o, P[0], (255, 255, 255), cv2.MARKER_CROSS, 13 * k, 2 * k, cv2.LINE_AA)      # the hit
    for t in q["turns"]:
        if t["what"] and (t["angle"] is None or t["angle"] >= 12):
            cv2.circle(o, pt(t["x"], t["y"]), 7 * k, (255, 120, 255), 2 * k, cv2.LINE_AA)
    if q["goal"]:
        cv2.circle(o, P[-1], 10 * k, (255, 255, 255), 2 * k, cv2.LINE_AA)
        cv2.circle(o, P[-1], 4 * k, COL[q["team"]], -1, cv2.LINE_AA)


def goal_front(o, x, y, w, goals, mark=None, count=False, flip=False):
    """The goal in five sections, 1 = post nearest to the attacking player ... 5 = far post, with a dot per goal.
    flip: draw 5 on the left, to match how that goal lies in the picture."""
    h = int(w * .36)
    if flip:
        goals = [dict(g, section=6 - g["section"], entry_cm=-g["entry_cm"], last=g is mark) if g.get("section") else g for g in goals]
        mark = dict(mark, section=6 - mark["section"]) if mark and mark.get("section") else mark
    cv2.rectangle(o, (x, y), (x + w, y + h), (46, 46, 46), -1)
    for i in range(5):
        a, b = x + w * i // 5, x + w * (i + 1) // 5
        n = sum(g.get("section") == i + 1 for g in goals)
        if mark and mark.get("section") == i + 1:
            cv2.rectangle(o, (a, y), (b, y + h), tuple(int(c * .45) for c in COL[mark["team"]]), -1)
        if i:
            cv2.line(o, (a, y), (a, y + h), (95, 95, 95), 1)
        s = str(n) if count else str(5 - i if flip else i + 1)
        z = .8 if count else .45
        tw = cv2.getTextSize(s, 0, z, 1)[0][0]
        cv2.putText(o, s, ((a + b - tw) // 2, y + (int(h * .42) if count else 15)), 0, z, (235, 235, 235) if count else (150, 150, 150), 2 if count else 1, cv2.LINE_AA)
    cv2.polylines(o, [np.array([(x, y + h), (x, y), (x + w, y), (x + w, y + h)])], False, (240, 240, 240), 3, cv2.LINE_AA)
    r = max(4, int(w * .0345 / .2 / 2))
    for g in goals:
        if g.get("entry_cm") is not None:
            c = (x + int(w * (.5 + g["entry_cm"] / 20)), y + h - r)
            last = g.get("last", mark is g)
            cv2.circle(o, c, r if last else max(3, r // 2), (60, 240, 250) if last else (150, 190, 200), -1, cv2.LINE_AA)
            cv2.circle(o, c, r if last else max(3, r // 2), (20, 20, 20), 1, cv2.LINE_AA)


def trail(o, P, c, t, dashed=False):
    """The way of the ball. Dashed = only a faint trace was seen."""
    if not dashed:
        cv2.polylines(o, [np.asarray(P, np.int32)], False, c, t, cv2.LINE_AA)
        return
    for a, b in zip(np.asarray(P, float), np.asarray(P, float)[1:]):
        n = max(1, int(np.hypot(*(b - a)) / 12))
        for k in range(n):
            u, v = a + (b - a) * k / n, a + (b - a) * (k + .55) / n
            cv2.line(o, (int(u[0]), int(u[1])), (int(v[0]), int(v[1])), c, t, cv2.LINE_AA)


def goal_map(goals, tr, title=""):
    """Picture with every goal: the way of the ball over the table and the section of the goal, one half per team."""
    p, W, H = tr.prof, 560, 860
    out = []
    for team in ("red", "blue"):
        side = "L" if tr.team["L"] == team else "R"
        G = [g for g in goals if g["team"] == team and g.get("counted") is not False]
        o = np.full((H, W, 3), 28, np.uint8)
        s, sg = 640.0, (1 if side == "R" else -1)            # always attacking upwards, near post on the player's side
        cx, top = W // 2, 250

        def pt(x, y):
            return int(cx + x * sg * s), int(top + (p["field_length"] / 2 - y * sg) * s)
        x, y, w, g_ = p["field_width"] / 2, p["field_length"] / 2, p["wall_width"] / 2, p["goal_width"] / 2
        cv2.rectangle(o, pt(-w * sg, y * sg), (pt(w * sg, 0)[0], H), (90, 130, 170), -1)
        cv2.rectangle(o, pt(-x * sg, y * sg), (pt(x * sg, 0)[0], H), (95, 115, 85), -1)
        for i, r in enumerate(p["rods"]):
            yr = (3.5 - i) * p["rod_spacing"]
            a, b = pt(-w * sg, yr), pt(w * sg, yr)
            if a[1] < H:
                cv2.line(o, a, b, (150, 150, 150), 2, cv2.LINE_AA)
                own = r["side"] == side
                cv2.putText(o, "keeper" if i in (0, 7) else r["name"], (5, a[1] + 4), 0, .36, COL[team] if own else COL["red" if team == "blue" else "blue"], 1, cv2.LINE_AA)
        cv2.line(o, pt(-g_, y * sg), pt(g_, y * sg), (255, 255, 255), 6)
        for k, g in enumerate(G):
            if not g.get("path"):
                continue
            P = np.array([pt(*q) for q in g["path"]])
            c = {"snake": (120, 255, 160), "open": (120, 220, 255), "closed": (240, 240, 240)}.get(g.get("grip"), (170, 170, 170))
            cv2.polylines(o, [P], False, (30, 30, 30), 4, cv2.LINE_AA)
            trail(o, P, c, 2, g.get("entry_seen") == "faint")
            cv2.circle(o, tuple(int(v) for v in P[-1]), 6, c, -1, cv2.LINE_AA)
        # the near post is where this team holds its handles
        gx, gw = cx - 150, 300
        near_left = pt(-g_ if side == "L" else g_, 0)[0] < cx
        q = np.zeros((130, gw + 8, 3), np.uint8) + 28
        goal_front(q, 4, 4, gw, G, count=True, flip=not near_left)
        o[96:96 + 130, gx - 4:gx + gw + 4] = q
        for i in range(5):
            n = i + 1 if near_left else 5 - i
            cv2.putText(o, str(n), (gx + gw * i // 5 + 24, 90), 0, .5, (170, 170, 170), 1, cv2.LINE_AA)
        cv2.putText(o, "%s: %d goal%s" % (team.upper(), len(G), "" if len(G) == 1 else "s"), (20, 36), 0, .9, COL[team], 2, cv2.LINE_AA)
        unseen = sum(g.get("section") is None for g in G)
        cv2.putText(o, "section 1 = post nearest to the player" + ("   (%d not seen)" % unseen if unseen else ""), (20, 62), 0, .45, (170, 170, 170), 1, cv2.LINE_AA)
        out.append(o)
    m = np.hstack([out[0], np.full((H, 6, 3), 80, np.uint8), out[1]])
    foot = np.full((40, m.shape[1], 3), 28, np.uint8)
    for x, c, t in ((20, (240, 240, 240), "closed hand"), (170, (120, 220, 255), "open hand"), (310, (120, 255, 160), "snake"), (410, (170, 170, 170), "grip not seen"), (560, (240, 240, 240), "dashed: faint trace")):
        trail(foot, [(x, 20), (x + 24, 20)], c, 3, "dashed" in t)
        cv2.putText(foot, t, (x + 32, 25), 0, .45, (200, 200, 200), 1, cv2.LINE_AA)
    cv2.putText(foot, title, (780, 25), 0, .45, (200, 200, 200), 1, cv2.LINE_AA)
    return np.vstack([m, foot])


def topdown(tr, st, H=720):
    p = tr.prof
    s = H / 1.36
    w = int(s * .96)
    o = np.full((H, w, 3), 30, np.uint8)

    def pt(X, Y):
        return int(w / 2 + X * s), int(H / 2 - Y * s)
    x, y, W, G = p["field_width"] / 2, p["field_length"] / 2, p["wall_width"] / 2, p["goal_width"] / 2
    cv2.rectangle(o, pt(-W, y), pt(W, -y), (90, 130, 170), -1)
    cv2.rectangle(o, pt(-x, y), pt(x, -y), (95, 115, 85), -1)
    for sg in (1, -1):
        cv2.line(o, pt(-G, sg * y), pt(G, sg * y), (255, 255, 255), 5)
    for r in tr.rods:
        q = st["rods"][r.i]
        cv2.line(o, pt(-W, r.y), pt(W, r.y), (190, 190, 190), 2, cv2.LINE_AA)
        if q["hand"]:
            sg = -1 if r.spec["side"] == "L" else 1
            cv2.circle(o, pt(sg * (W + .07), r.y), 9, (150, 190, 240), -1, cv2.LINE_AA)
        for f, lean in zip(r.off, r.foot):
            X = r.slide + f
            if r.theta is not None:
                cv2.line(o, pt(X, r.y), pt(X + lean, r.y + r.forward * p["foot_length"] * np.sin(r.theta)), (255, 255, 255), 5, cv2.LINE_AA)
            cv2.circle(o, pt(X, r.y), 7, COL[r.colour], -1, cv2.LINE_AA)
    way(o, st.get("replay"), pt)
    b = st["ball"]
    if b["last"] is not None:
        cv2.circle(o, pt(*b["last"]), 9, (60, 240, 250), -1 if b["seen"] else 2, cv2.LINE_AA)
    return o


def screen(frame, tr, st):
    """The live view: camera with overlay on the left, model of the table and game facts on the right."""
    H = 720
    o = overlay(frame, tr, st)
    p = st.get("path")
    k = max(1, round(tr.cam.h / 720))
    if p:
        z = tr.prof["ball_diameter"] / 2
        q = [np.linspace(a, b, 8) for a, b in zip(p["points"], p["points"][1:])]
        if q:
            q = np.concatenate(q)
            uv = tr.cam.project(np.c_[q, np.full(len(q), z)])
            col = (80, 255, 80) if p["end"] == "goal" else (80, 200, 255)
            cv2.polylines(o, [(uv * 8).round().astype(np.int32)], False, col, 2 * k, cv2.LINE_AA, 3)
            h = p["first_in_way"]
            if h:
                a = tr.cam.project(np.array([h["x"], h["y"], z]))
                cv2.drawMarker(o, (int(a[0]), int(a[1])), (255, 255, 255), cv2.MARKER_TILTED_CROSS, 18 * k, 3 * k)
    q = st.get("scout")
    if q:
        from .scout import over_goal
        over_goal(o, tr, q["rod"], q["now"], q["soon"], k)
    if st.get("replay"):
        way(o, st["replay"], lambda x, y: tuple(int(v) for v in tr.cam.project(np.array([x, y, tr.prof["ball_diameter"] / 2]))), k)
    o = cv2.resize(o, (int(H * o.shape[1] / o.shape[0]) // 2 * 2, H), interpolation=cv2.INTER_AREA)
    t = topdown(tr, st, 560)
    side = np.full((H, 560, 3), 28, np.uint8)
    side[H - 560:, : t.shape[1]] = t[:, :560]
    x = t.shape[1] + 8

    def put(s, x, y, size=.55, col=(230, 230, 230), th=1):
        cv2.putText(side, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, size, col, th, cv2.LINE_AA)
    sc, se, ph = st["score"], st["sets"], st.get("phase") or dict(kind="practice")
    put("RED", 24, 40, .8, COL["red"], 2)
    put(str(sc["red"]), 100, 48, 1.4, (255, 255, 255), 3)
    put("BLUE", 210, 40, .8, COL["blue"], 2)
    put(str(sc["blue"]), 300, 48, 1.4, (255, 255, 255), 3)
    put("games %d - %d" % (se["red"], se["blue"]), 24, 80, .55, (170, 170, 170))
    put("MATCH %d OVER" % ph["match"] if ph["kind"] == "over" else "PRACTICE" if ph["kind"] == "practice" else "MATCH STARTING?" if ph["kind"] == "maybe" else
        "MATCH %d, break" % ph["match"] if ph["pause"] else "MATCH %d, GAME %d" % (ph["match"], ph["game"]), 170, 82, .62,
        (90, 220, 120) if ph["kind"] == "match" else (110, 200, 255), 2)
    c = st.get("possession")
    if c:
        late = c["seconds"] > 10
        put("%s %s  %.1f s" % (c["team"], tr.prof["rods"][c["rod"]]["name"], c["seconds"]), 24, 115, .7,
            (60, 60, 255) if late else COL[c["team"]], 2)
    b = st["ball"]
    if b["seen"]:
        put("ball %.0f km/h" % (b["speed"] * 3.6), 270, 142, .5)
    elif b["missing"] > .3:
        put("ball not visible", 270, 142, .5, (150, 150, 150))
    gs = [g for g in st.get("goals", []) if g.get("counted") is not False]
    if gs:                                                   # last goal: where it went in and how it was shot
        g = gs[-1]
        same = [q for q in gs if q["team"] == g["team"]]
        goal_front(side, 400, 12, 146, same, g, flip=g["team"] == tr.team["R"])
        a = " ".join(str(v) for v in (tr.prof["rods"][g["rod"]]["name"] if g["rod"] is not None else "", g.get("grip") or "", hit_name(g)) if v)
        put(a, 400, 82, .4, COL[g["team"]])
        put(("via " + ", ".join(g["via"]))[:30] if g.get("via") else "", 400, 97, .34, (190, 190, 190))
    if q:                                                    # the goalie against the 3-rod that has the ball
        if q["soon"] is not None:
            i = int(np.argmax(q["soon"]))
            put("shoot %s: %.0f%%" % (NAMES[i], 100 * q["soon"][i]), 24, 142, .5, (120, 230, 120) if q["soon"][i] >= .75 else (170, 170, 170))
        else:
            put("learning goalie %d/%d" % (q["known"], ENOUGH), 24, 142, .5, (150, 150, 150))
    rec = getattr(tr, "_recent", [])
    rec = (rec + [e for e in st.get("events", []) if e["kind"] in ("GOAL", "shot", "pass", "point", "loose ball caught", "break", "possession over 12 s", "match started", "match over")])[-14:]
    tr._recent = rec
    for i, e in enumerate(rec[::-1]):
        big = e["kind"] in ("GOAL", "point", "match started", "match over")
        how = " ".join(v for v in ({"snake": "snake", "open": "open"}.get(e.get("grip"), ""), hit_name(e)) if v)
        s = {"shot": (how or "shot") + ": " + str(e.get("result")), "pass": " ".join(v for v in (how, e.get("lane"), "pass") if v), "GOAL": "GOAL" + (" in %d" % e["section"] if e.get("section") else ""), "loose ball caught": "catch (%s)" % e.get("level"), "point": "counter +1"}.get(e["kind"], e["kind"])
        put("%d:%02d" % (e["t"] // 60, e["t"] % 60), x, 185 + 36 * i, .4, (130, 130, 130))
        put(s[:30], x, 202 + 36 * i, .45 if len(s) < 19 else .36, COL.get(e.get("team"), (210, 210, 210)), 2 if big else 1)
    return np.hstack([o, side])
