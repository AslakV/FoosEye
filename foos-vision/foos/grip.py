"""How is the handle held? Closed hand, open hand or snake (on the wrist).

Works on a small picture of the handle, turned so that the rod runs from left (table) to right (player)
and 1 pixel = 1 mm. No trained model: it only measures where there is skin around the rod.
"""
import cv2
import numpy as np

NOTCH = 13                                # mm: this deep a notch means the thumb is opposite the fingers
X0, W, H = -60, 240, 200                 # mm: how much is shown before the handle starts, width, height


def _frame(cam, prof, rod, slide):
    """Where the handle picture lies in the camera picture: 2x3 matrix, table edge, part outside, px per mm"""
    sp = prof["rods"][rod]
    sg = -1 if sp["side"] == "L" else 1
    x0 = prof["wall_width"] / 2 + .04 + sp["handle"] + sg * slide
    y, z = (3.5 - rod) * prof["rod_spacing"], prof["rod_height"]
    a, b, rail = cam.project(np.array([[sg * x0, y, z], [sg * (x0 + .1), y, z], [sg * (prof["wall_width"] / 2 + .05), y, z]]))
    u = (b - a) / 100
    v = np.array([-u[1], u[0]])
    v = -v if v[1] < 0 else v
    o = a + u * X0 - v * H / 2
    M = np.float32([[u[0], v[0], o[0]], [u[1], v[1], o[1]]])
    edge = int(np.clip((rail - o) @ u / (u @ u), 0, W))       # everything left of this belongs to the table
    corners = o + np.array([[0, 0], [W, 0], [0, H], [W, H]]) @ np.stack([u, v])
    out = ((corners < 0) | (corners >= [cam.w, cam.h])).any(1).mean()
    return M, edge, float(out), float(np.linalg.norm(u))


def _cut(frame, M):
    return cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)


def _skinlike(L, a, b):
    skin = (L > 55) & (a >= 5) & (a <= 34) & (b >= 1) & (b <= 38) & (a + b > 13) & (b < 2.6 * a + 6)
    return skin, (L > 130) & (np.abs(a) < 8) & (np.abs(b) < 14)


class Grip:
    def __init__(self, cam, prof, samples):
        """samples: pictures spread over some minutes. What looks like skin in nearly all of them and never
        changes is scenery (floor lines, wood) and does not count as a hand."""
        self.cam, self.prof = cam, prof
        n, B = 0, []
        for f in samples:
            lab = cv2.cvtColor(cv2.resize(f, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).astype(np.int16)
            s, g = _skinlike(lab[..., 0], lab[..., 1] - 128, lab[..., 2] - 128)
            n = n + (s | g)
            B.append(lab[..., 0].astype(np.uint8))
        B = np.sort(np.stack(B), 0)
        k = max(1, len(B) // 10)
        still = B[-1 - k].astype(np.int16) - B[k] < 16
        m = ((n >= .85 * len(samples)) & still).astype(np.uint8) * 255
        self.scenery = cv2.resize(cv2.dilate(m, np.ones((3, 3))), (cam.w, cam.h), interpolation=cv2.INTER_NEAREST)

    def crop(self, frame, rod, slide):
        M, edge, out, px = _frame(self.cam, self.prof, rod, slide)
        return _cut(frame, M), edge, out, px, _cut(self.scenery, M) > 127

    def thumb_low(self, rod):
        """In the handle picture of this rod, is the thumb of a right hand (seen on its back) below the rod?"""
        M = _frame(self.cam, self.prof, rod, 0)[0]
        return bool(M[0, 0] * M[1, 1] > M[0, 1] * M[1, 0])

    def look(self, frame, rod, slide):
        """closed / open / snake / unclear / None, and the measurements"""
        im, edge, out, px, scenery = self.crop(frame, rod, slide)
        if out > .4:
            return None, None
        k = measure(im, edge, scenery)
        return judge(k), k


def _lab(im):
    return cv2.cvtColor(cv2.GaussianBlur(im, (0, 0), 1.2), cv2.COLOR_BGR2LAB).astype(np.float32) - np.float32([0, 128, 128])


def vote(crops):
    """The grip over several pictures before the hit -> name, share of the pictures that agree"""
    n = {}
    for im, edge, out, px, scenery in crops:
        g = None if out > .4 else judge(measure(im, edge, scenery))
        if g:
            n[g] = n.get(g, 0) + 1
    clear = sum(v for k, v in n.items() if k != "unclear")
    if not clear or clear < 2 and clear < len(crops) / 2:
        return None, 0.0
    k = n.get("snake", 0)
    if k >= max((.4 if k > 2 else .5) * clear, n.get("open", 0)):                      # seen while the wrist turns, some pictures look different
        return "snake", k / clear
    k = "open" if n.get("open", 0) >= .4 * clear else "closed"
    share = n.get(k, 0) / clear
    return (k if share > .6 or k == "open" else "unclear"), share


def _masks(lab, edge, scenery=None):
    """Where is skin, and where is white glove? 0/1"""
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    skin, glove = _skinlike(L, a, b)
    skin[:, :edge + 2] = glove[:, :edge + 2] = False         # the table itself
    if scenery is not None:                                  # floor lines and wood that always look like skin
        skin &= ~scenery
        glove &= ~scenery
    box = np.s_[H // 2 - 60:H // 2 + 60, 8:-X0 + 85]
    core = np.s_[H // 2 - 34:H // 2 + 35, -X0 - 25:-X0 + 80]
    if skin[box].sum() > 200:                                # reddish floor and shade are much darker than the hand
        skin &= L > .48 * np.percentile(L[box][skin[box]], 80)
    out = []
    for m in (skin, glove):
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3)))
        near = int(m[core].sum()) - int(m[H // 2 - 14:H // 2 + 15, core[1]].sum())           # a reddish handle is not a hand
        out.append((cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5))), int(m[box].sum()), near))
    return out


WT = np.float32([.4, 1, 1])                                  # brightness counts less than colour


def _bar(lab, edge, hand):
    """The visible part of the handle: a straight, evenly coloured bar, wider than the rod, in another
    colour than the hand. Returns length (mm), start, colour."""
    c, best = H // 2, (0, 0, None)
    bg = np.median(lab[np.r_[4:24, H - 24:H - 4]].reshape(-1, 3), 0)
    for off in (-6, 0, 6):                                   # the handle may sit a little beside the computed line
        q = lab[c + off - 11:c + off + 12]
        mid = np.median(q, 0)
        sd = np.abs(q - mid).mean(0) @ WT
        for s in range(max(edge + 2, 8), 140, 4):
            ref = np.median(mid[s:s + 14], 0)
            tone = np.hypot(*(ref - hand)[1:])               # skin varies in brightness, much less in tone
            white = ref[0] > hand[0] + 40 and np.hypot(ref[1], ref[2]) < 7
            if not white and (tone < 12 or tone < 16 and ref[0] < hand[0] + 25):
                continue
            if np.abs(ref - bg) @ WT < 9:
                continue                                     # just the floor behind it
            same = (np.abs(mid - ref) @ WT < 18) & (sd < 14)
            k = s
            miss = 0
            while k < W and miss < 7:                        # small highlights and wrinkles are fine
                miss = 0 if same[k] else miss + 1
                k += 1
            n = k - miss - s
            if max(best[0], 11) < n < 140:                   # longer than any handle: something on the floor
                out = [np.abs(np.median(lab[c + off + d - 4:c + off + d + 5, s:s + n], 0) - ref) @ WT for d in (-25, 25)]
                if min((o > 13).mean() for o in out) > .4:   # it has an edge on both sides
                    best = (n, s, ref)
    return best


def _describe(lab, m, edge):
    """Numbers for one explanation of where the hand is (mm)."""
    c = H // 2
    side = np.r_[c - 48:c - 17, c + 18:c + 49]
    q = lab[side][m[side] > 0]
    if len(q) < 150:
        n, at, ref = _bar(lab, edge, np.float32([-99, 0, 0]))
        return dict(hand=False, bare=n)
    n, at, ref = _bar(lab, edge, np.median(q, 0))
    if n >= 45:                                              # handle in a skin-like colour: take it out of the hand
        m = m & ~(np.hypot(*(lab - ref)[..., 1:].transpose(2, 0, 1)) < .5 * np.hypot(*(ref - np.median(q, 0))[1:]))
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3)))
    k, lb, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8))      # keep what comes close to the rod
    near = lb[c - 34:c + 35, 5:-X0 + 100]
    m = np.isin(lb, [i for i in range(1, k) if (near == i).sum() > 60])
    axis = m[c - 5:c + 6].mean(0)                            # rod or handle covered by the hand?
    up, down = m[c - 45:c - 9].sum(0), m[c + 10:c + 46].sum(0)     # mm of skin on either side
    xs = np.where(np.maximum(up, down) + 11 * axis > 7)[0]
    if len(xs) < 12:
        return dict(hand=False, bare=n)
    f = int(xs[0])                                           # front of the hand (towards the table)
    fu, fd = np.where(up > 6)[0], np.where(down > 6)[0]
    fu, fd = (int(fu[0]) if len(fu) else W), (int(fd[0]) if len(fd) else W)
    fork = int(((up > 5) & (down > 5) & (axis < .35))[f:f + 60].sum())
    # the notch between thumb and fingers: no skin, but skin above and below it, and open towards the table
    z = m[c - 46:c + 47] > 0
    above, below = np.maximum.accumulate(z, 0), np.maximum.accumulate(z[::-1], 0)[::-1]
    gap = ~z & above & below & ~np.maximum.accumulate(z, 1)
    notch = int((gap.sum(0) >= 4)[f:f + 60].sum())
    g = slice(f, min(f + 100, W))
    return dict(notch=notch, hand=True, bare=n, at=at + X0, beside=int((np.maximum(up, down)[at:at + max(n, 1)] > 7).sum()), front=f + X0,
                cover=int((axis[g] > .5).sum()), touch=int((np.maximum(up, down)[g] > 7).sum()),
                lead=abs(fu - fd), fork=fork, up=fu - f, down=fd - f)


def measure(im, edge, scenery=None):
    lab = _lab(im)
    (skin, n0, a), (glove, n1, b) = _masks(lab, edge, scenery)
    d = [_describe(lab, m, edge) if n > 300 else None for m, n in ((skin, n0), (glove, n1))]
    if a < .1 * b:
        d[0] = None                                          # a glove, and the reddish thing is the handle
    for k in d:                                              # one of them may show the handle lying free in the hand
        if k and judge(k) in ("snake", "open"):
            return k
    k = d[0] if a > .3 * b else d[1]                         # a hand is bare or gloved, not both
    return k or dict(hand=False, bare=0)


def judge(k):
    """closed, open, snake, unclear, or None (nobody / cannot be seen)"""
    if not k["hand"]:
        return None
    if k["cover"] < 36 and k["bare"] >= 28 and k["beside"] >= 25 and k["touch"] >= 45 and k["bare"] + 8 > k["cover"] or \
            k["cover"] < 30 and k["bare"] >= 12 and k["touch"] >= 85 and k["fork"] >= 15:
        # the handle is seen below the hand. On the wrist (snake) nearly all of it, or the hand is far in front of it.
        # Otherwise it lies in the open palm, with the fingers around its front part
        if k["front"] > 25:
            return None                                      # still reaching for it
        if (k["at"] <= 8 and k["cover"] <= 20 or k["at"] <= 20 and k["cover"] <= 5) and k["front"] < -20 and k["bare"] >= 35:
            return "snake"                                   # free from its very beginning, and the hand is in front of it
        return "open" if k["bare"] < 75 and (k["front"] > -40 or k["bare"] < 45 and k["cover"] > 14) else "snake"
    if k["cover"] <= 8 and k["front"] <= -45 and k["touch"] >= 55 and k["fork"] < 20:
        return "snake"                                       # the hand is far in front of the handle (dark handle on a dark floor)
    if k["touch"] < 35 or k["cover"] < 25:
        return None if k["bare"] > 60 else "unclear"
    return "closed"                                          # the hand is around it. A thumb along the fingers cannot be told apart


# ---- open or closed? --------------------------------------------------------------------------------------------
# With a closed hand the wrist turns during the shot and the fingers stay round the handle. An open hand opens during
# the shot: the handle comes free. In one shot this is often blurred or hidden, so the shots of a rod are judged together.

def _shape(crop, thumb_low):
    """The outline of the hand, turned so that the thumb of a hand from above is at the top (mm); None: no hand"""
    im, edge, out, px, scenery = crop
    if out > .4:
        return None
    if thumb_low:
        im, scenery = im[::-1], scenery[::-1]
    (skin, n0, a), (glove, n1, b) = _masks(_lab(im), edge, scenery)
    m, n = (skin, n0) if a > .3 * b else (glove, n1)
    if n < 300:
        return None
    c = H // 2
    k, lb, _, _ = cv2.connectedComponentsWithStats(m)
    near = lb[c - 34:c + 35, 5:-X0 + 105]
    m = np.isin(lb, [i for i in range(1, k) if (near == i).sum() > 60])[c - 55:c + 56]
    xs = np.where(m.sum(0) > 4)[0]
    if len(xs) < 20:
        return None
    f = int(xs[0])
    top, low = lambda d: int(m[:, min(f + d, W - 1)].argmax()) - 55, lambda d: 55 - int(m[::-1, min(f + d, W - 1)].argmax())
    axis = m[50:61].mean(0)
    line = m[46:65, 5 - X0:80 - X0].mean(0)                  # the handle, 5 to 80 mm from its front end
    fork = (m[10:46].sum(0) > 5) & (m[65:101].sum(0) > 5) & (axis < .35)
    return dict(front=f + X0, low10=low(10), top10=top(10), thick30=low(30) - top(30), fork=int(fork[f:f + 60].sum()),
                cover=int((axis[f:f + 100] > .5).sum()), free=int((line < .3).sum()))


def opens(before, during, thumb_low, name=None):
    """Does this shot look like one with an open hand? before: pictures 0.6 to 0.17 s before the hit, during: from
    0.3 s before to 0.1 s after it; name: what vote() said. True, False, None (cannot be seen) or "closed" (a plain fist)"""
    A = [q for q in (_shape(c, thumb_low) for c in before) if q]
    if len(A) < 2:
        return True if name == "open" else None
    mid = {k: float(np.median([q[k] for q in A])) for k in A[0]}
    if thumb_low:                                            # seen into the palm: the handle lies in it, fingers on one side ...
        palm = mid["fork"] >= 30 and mid["cover"] <= 38 and mid["top10"] > -50 and mid["front"] > -15
        # ... or stretched out along the rod, in front of the handle
        along = mid["front"] <= -13 and mid["cover"] <= 37 and abs(mid["top10"]) <= 9 and mid["low10"] >= 10
        return name == "open" or palm or along
    if name == "snake":
        return None
    blunt = mid["low10"] - mid["top10"]                      # thumb on one side, fingers on the other, already at the front
    if blunt >= 50:
        return "closed" if blunt >= 60 else False
    B = [q["free"] for q in (_shape(c, thumb_low) for c in during) if q]
    freed = max(B) - mid["free"] if len(B) > 2 else 0        # seen on the back of the hand: flat, and it lets go of the handle
    flat = mid["low10"] <= 16 and mid["top10"] > -40 and mid["thick30"] <= 70 and mid["free"] <= 10     # thumb or finger stretched out along the rod
    return name == "open" or flat or freed >= 24 and mid["thick30"] <= 64 and -14 <= mid["top10"] <= 5


def settle(shots, palm):
    """The grip for every shot of one rod, from what the shots around it looked like. A player seldom changes between
    open and closed. shots: [(what vote() said, what opens() said)] in the order of time; palm: the camera sees into the
    palm (see thumb_low), which tells much more than the back of the hand. -> names, None = cannot be seen"""
    keep, limit = (.8, .5) if palm else (.9, .32)
    seen = np.array([c is not None and (n != "snake" or c is True) for n, c in shots], bool)
    wide = np.array([c is True for _, c in shots], float) * seen
    i, out = np.arange(len(shots)), []
    for k, (name, cue) in enumerate(shots):
        if name == "snake" and cue is not True:
            out.append("snake")
        elif name not in ("open", "closed", "snake") and cue is not True:
            out.append(None)
        else:
            w = keep ** np.abs(i - k) * np.where(i == k, 1.5, 1) * seen
            share = (np.sum(w * wide) + .15) / (w.sum() + 1)
            out.append("open" if share >= limit and cue != "closed" else "closed")
    return out
