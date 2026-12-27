"""What the player did with the ball up to the hit: the style of a shot, and where a pass from the 5-rod went.

start:     front pin (the ball under the toe, in front of the figure), back pin (behind it) or beside the foot
pull/push: moved sideways by the figure that shoots, towards the player or away from him
pull-push: a fake: pulled first, then quickly pushed the other way and shot. push-pull the other way round
kick:      one quick pass to the figure next to it, which shoots at once: pull kick, push kick
tic-tac:   several quick passes between the figures of the rod, right up to the shot
jump over: the ball lies still, but another figure than the one that stood at it shoots
slingshot: banged into the side wall and hit as it comes back; bank: it only bounces off (both seen in the close look, slowmo.py)
stick wall: the ball is played to the side wall, waited for there, and hit straight along it: no cut back needed
wall pass: the 3-rod that receives stands with its outer figure at the wall; every other pass is a lane pass"""
import numpy as np

QUICK = .60                    # seconds from one figure to the next, and from there to the hit


def legs(T, X, h=.016, edge=.005):
    """Cut a sideways movement into its legs, one for each direction: (from t, to t, how far). Less than h is no leg.
    A leg begins when the ball has left its start by 5 mm and ends when it is within 5 mm of its end: rests are not part of it."""
    out, a, best, way = [], 0, 0, 0                              # a: start of this leg, best: furthest point so far
    for i in range(1, len(X)):
        if way == 0:
            lo, hi = a + int(np.argmin(X[a:i + 1])), a + int(np.argmax(X[a:i + 1]))
            if X[hi] - X[lo] > h:
                a, best, way = min(lo, hi), max(lo, hi), 1 if hi > lo else -1
        elif (X[i] - X[best]) * way >= 0:
            best = i
        elif (X[best] - X[i]) * way > h:
            out.append((a, best))
            a, best, way = best, i, -way
    if way:
        out.append((a, best))
    r = []
    for a, b in out:
        q = X[a:b + 1]
        near, there = np.flatnonzero(np.abs(q - X[a]) < edge), np.flatnonzero(np.abs(q - X[b]) < edge)
        r.append((float(T[a + (near[-1] if len(near) else 0)]), float(T[a + (there[0] if len(there) else b - a)]), float(X[b] - X[a])))
    return r


def lead_up(balls, rods, feet, y, d, t, near=(), reach=.115):
    """balls: (t, x, y) of the last two seconds. rods: (t, slide, angle) of the rod. feet: where the feet are when the slide is 0.
    y: the rod's Y, d: +1 or -1, where it attacks, t: the moment of the hit. near: places (t, x, y) from the close look, exact but
    only for the last half second.
    -> dict(moved: how far the ball went in the last .35 s before the hit, stood: the figure that had it when it lay still,
            swaps: quick changes of figure right up to the hit, went: direction of the last one,
            shift: how far it was carried sideways since it lay still, + = to the right in the picture,
            fake: how far it was moved the other way just before that, rock: how wide the ball was rocked, start: how it was held) or None if too little was seen"""
    q = [p for p in balls if t - 2.0 < p[0] <= t + .004]
    while q and abs(q[-1][2] - y) >= reach and q[-1][0] > t - .12:         # already on its way
        q.pop()
    k = len(q)
    while k and abs(q[k - 1][2] - y) < reach and (k == len(q) or q[k][0] - q[k - 1][0] < .4):
        k -= 1
    q = np.array(q[k:], float).reshape(-1, 3)
    if len(q) < 3 or len(rods) < 2:
        return None
    S = np.array([r[:3] for r in rods], float)
    T, X = q[:, 0], q[:, 1]
    D = np.abs(X[:, None] - np.interp(T, S[:, 0], S[:, 1])[:, None] - feet)
    who = np.where(D.min(1) < .040, D.argmin(1), -1)
    held, times = [], []
    for u, w in zip(T, who):
        if w < 0:
            continue
        if held and held[-1][0] == w:
            held[-1][2] = u
        else:
            held.append([w, u, u])
    x_at = lambda u: X[int(np.argmin(np.abs(T - u)))]
    for a, b in zip(held, held[1:]):
        if b[1] - a[2] < QUICK and abs(x_at(b[1]) - x_at(a[2])) > .03 or abs(x_at(b[2]) - x_at(a[1])) > .06:
            times.append((b[1], b[0] - a[0]))                   # the ball went there, not only the rod
    n, last, went = 0, t, 0
    for u, w in times[::-1]:
        if last - u > QUICK:
            break
        n, last, went = n + 1, u, went or int(np.sign(w))
    p = np.array([a for a in near if t - .36 < a[0] <= t + .004 and abs(a[2] - y) < reach], float).reshape(-1, 3)
    p = p if len(p) > 2 else q[T > t - .36]
    end = float(np.median(p[-2:, 1])) if len(p) else float(X[-1])
    drift = end - p[:, 1] if len(p) > 1 else np.zeros(1)
    drift = float(drift[np.abs(drift).argmax()])
    moved = abs(drift) if len(p) > 1 else None
    here = np.abs(X - np.median(X[-3:])) < .02                  # since the ball lies where it was hit
    k = len(T) - int(np.argmax(~here[::-1])) if not here.all() else 0
    w = who[k:][(T[k:] < t - .10) & (T[k:] > t - 1.2) & (who[k:] >= 0)]
    # the last movement before the hit, and a quick one the other way before that: a fake
    m = T > t - 1.6
    A = np.c_[T[m], X[m]]
    if len(p) > 2 and len(near) > 2:
        n0 = np.array([a[:2] for a in near if a[0] <= t + .004 and abs(a[2] - y) < reach], float).reshape(-1, 2)
        A = np.r_[A[A[:, 0] < n0[0, 0] - .01], n0] if len(n0) else A
    if len(A) > 1:                                              # only since it is there: not before it was lost, or jumped
        dt, dx = np.diff(A[:, 0]), np.abs(np.diff(A[:, 1]))
        cut = np.flatnonzero((dt > .3) | (dx > .05) & (dx / np.maximum(dt, .008) > 3.5))
        A = A[cut[-1] + 1:] if len(cut) else A
    W, fake, final, rock = legs(A[:, 0], A[:, 1]) if len(A) > 4 else [], 0.0, 0.0, 0.0
    small = [abs(w[2]) for w in W[:-1] if abs(w[2]) < .04]
    if len(small) > 1:                                          # a pinned ball is often rocked to and fro all the time: that is not
        rock = float(np.median(small))                          # a movement towards the shot yet, and no fake
    if W and t - W[-1][1] < .3 and abs(W[-1][2]) > max(.022, 1.5 * rock):
        final = W[-1][2]
        if len(W) > 1 and W[-1][0] - W[-2][1] < .3 and max(.045, 1.6 * rock) < abs(W[-2][2]) < .22 and abs(W[-2][2]) / max(W[-2][1] - W[-2][0], .02) > .3:
            fake = W[-2][2]
    elif rock and moved is not None and moved < .04:
        moved, drift = min(moved, .012), 0.0
    # when did it lie still for the last time (less than 1 cm in 0.12 s), and how was it held there?
    shift, start = 0.0, None
    for i in range(len(T) - 1, -1, -1):
        if T[i] < t - 1.5:
            break
        m = (T >= T[i] - .125) & (T <= T[i])
        if m.sum() >= 3 and np.ptp(T[m]) > .07 and np.ptp(X[m]) < .010:
            shift = end - float(np.median(X[m]))
            f, a = float(np.median((q[m, 2] - y) * d)), float(np.interp(T[i], S[:, 0], S[:, 2]))
            start = "front pin" if f > .028 and a > 12 else "back pin" if f < -.028 and a < -12 else "beside" if abs(f) < .028 else None
            break
    return dict(moved=moved, stood=int(np.bincount(w).argmax()) if len(w) else None, swaps=n, went=went, shift=final or (0.0 if rock else shift if abs(shift) > abs(drift) else drift),
                fake=fake, rock=rock, start=start)


def lane(x, slide, feet, xw):
    """Wall or lane pass? x: where the ball arrived at the 3-rod, slide: where that rod stood"""
    f = slide + np.asarray(feet)
    side = np.sign(x) or 1.0
    return "wall" if side * x > xw - .07 and max(side * f) > xw - .05 else "lane"
