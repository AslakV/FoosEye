"""Tables get pushed. This keeps the picture lined up with the solved table, without starting again.

Some hundred well-visible spots on the fixed parts of the table (rails, side strips, far end wall) are followed
from the reference picture to the present one (sparse optical flow). If they moved together, the table moved.
From then on every picture is moved back, so that everything learned at the start stays valid.
"""
import cv2
import numpy as np

SMALL, BIG, LOST = .7, 4.0, 40.0          # pixels in a picture of 1080 lines


class Follow:
    def __init__(self, cam, prof, bg):
        self.cam = cam
        self.k = 1 if cam.h <= 800 else 1.5                  # 720 lines are enough for 0.2 pixel
        self.size = (round(cam.w / self.k), round(cam.h / self.k))
        self.ref = self._grey(bg)
        m = cv2.resize(self._fixed(prof), self.size, interpolation=cv2.INTER_NEAREST)
        self.p = cv2.goodFeaturesToTrack(self.ref, 250, .02, max(5, self.size[1] // 100), mask=m)
        W, L = prof["wall_width"] / 2, 3.5 * prof["rod_spacing"]
        self.corners = cam.project(np.array([[sx * W, sy * L, prof["rod_height"]] for sx in (-1, 1) for sy in (-1, 1)]))
        q = cam.project(np.array([[x, y, z] for x in (-.78, .78) for y in (-L - .12, L + .25) for z in (0, .16)]))      # table and handles
        x, y = np.clip([q.min(0), q.max(0)], 0, [cam.w, cam.h]).astype(int).T
        self.box = (x[0], y[0], x[1], y[1])
        self.mm = 1000 * W * 2 / (np.linalg.norm(self.corners[2] - self.corners[0]) * 1080 / cam.h)      # millimetres per pixel, near end
        self.A = None                                        # reference -> present picture; None = nothing moved
        self.last = []                                       # the latest measurements
        self.moves = []                                      # (t, pixels, applied) for the log
        self.blind = 0

    def _grey(self, im):
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        return g if self.k == 1 else cv2.resize(g, self.size, interpolation=cv2.INTER_AREA)

    def _fixed(self, prof):
        """Mask of the parts of the picture that belong to the table and never move on it."""
        c, m = self.cam, np.zeros((self.cam.h, self.cam.w), np.uint8)
        W, L = prof["wall_width"] / 2, prof["field_length"] / 2

        def area(x0, x1, y0, y1, z):
            y = np.linspace(y0, y1, 12)
            q = np.r_[c.project(np.c_[np.full(12, x0), y, np.full(12, z)]), c.project(np.c_[np.full(12, x1), y[::-1], np.full(12, z)])]
            cv2.fillPoly(m, [q.round().astype(np.int32)], 255)
        for s in (-1, 1):
            area(s * (W - .03), s * (W + .05), -L - .01, L + .11, prof["rail_height"])
        area(-.3, .3, L + .004, L + .11, .05)
        return m

    def measure(self, frame, t):
        """Compare this picture with the reference. Returns the movement of the four corners (pixels at 1080 lines)."""
        if self.p is None or len(self.p) < 25:
            return None
        g = self._grey(frame)
        start = self.p if self.A is None else cv2.transform(self.p * self.k, self.A).astype(np.float32) / self.k
        kw = dict(winSize=(21, 21), maxLevel=3, criteria=(3, 30, .01), flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
        q, a, _ = cv2.calcOpticalFlowPyrLK(self.ref, g, self.p, start.copy(), **kw)
        b, c, _ = cv2.calcOpticalFlowPyrLK(g, self.ref, q, self.p.copy(), **kw)
        ok = (a[:, 0] > 0) & (c[:, 0] > 0) & (np.abs(b - self.p).max((1, 2)) < .5)
        good = False
        if ok.sum() >= max(20, .2 * len(ok)):
            M, inl = cv2.estimateAffine2D(self.p[ok] * self.k, q[ok] * self.k, method=cv2.RANSAC, ransacReprojThreshold=1.2 * self.cam.h / 1080)
            if M is not None and inl.sum() >= max(18, .55 * ok.sum()):
                x = self.p[ok][inl[:, 0] > 0][:, 0] * self.k      # seen on both sides of the table?
                mid = self.corners.mean(0)
                good = min((x[:, 0] < mid[0]).mean(), (x[:, 0] > mid[0]).mean()) > .12 and np.ptp(x[:, 1]) > .4 * np.ptp(self.corners[:, 1])
        if not good:
            self.blind += 1
            return None
        self.blind = 0
        d = (self.corners @ M[:, :2].T + M[:, 2] - self.corners) * 1080 / self.cam.h
        self.last = (self.last + [(t, d, M)])[-5:]
        return d

    def decide(self, t, calm):
        """Take over a movement: small ones in a calm moment, a real push at once. Three measurements must agree."""
        q = self.last[-3:]
        if len(q) < 3 or t - q[0][0] > 6:
            return False
        D = np.stack([d for _, d, _ in q])
        if np.abs(D - np.median(D, 0)).max() > .8:
            return False
        now = 0 if self.A is None else (self.corners @ self.A[:, :2].T + self.A[:, 2] - self.corners) * 1080 / self.cam.h
        off = float(np.linalg.norm(np.median(D, 0) - now, axis=1).max())
        if off < BIG:                                        # a small one: be patient, five measurements must show it
            if not calm or len(self.last) < 5 or t - self.last[0][0] > 9:
                return False
            off = float(np.linalg.norm(np.median([d for _, d, _ in self.last], 0) - now, axis=1).max())
            q = self.last
            if off < max(SMALL, .5 * 1080 / self.cam.h):
                return False
        self.A = np.median([m for _, _, m in q], 0)
        self.moves.append((t, off))
        return True

    @property
    def lost(self):
        """Moved so far that starting again is better."""
        return self.A is not None and np.linalg.norm(self.corners @ self.A[:, :2].T + self.A[:, 2] - self.corners, axis=1).max() * 1080 / self.cam.h > LOST

    def steady(self, frame):
        """The picture as it would look if the table had not moved."""
        if self.A is None:
            return frame
        x0, y0, x1, y1 = self.box
        M = self.A.copy()
        M[:, 2] += M[:, :2] @ [x0, y0]
        out = frame.copy()
        out[y0:y1, x0:x1] = cv2.warpAffine(frame, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        return out
