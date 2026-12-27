"""Is the table found from any side? Draws a simple table as seen by cameras in many places, and lets the program
work out where the camera is.

  python tests/check_cameras.py [folder for the pictures]
"""
import os, sys, time
import cv2
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from foos.table import Camera, CalibrationError, find, load_profile, rod_y

P = load_profile()
# name: place of the camera (metres; the table is 0.7 wide and lies along the second axis), what is up in the picture,
# turned by, focal length / picture width, picture size, lens distortion
VIEWS = {
    "behind a goal": ((0, -1.25, 1.5), (0, 1, 0), 0, .8, (1280, 720), 0),
    "behind a goal, upside down": ((0, -1.25, 1.5), (0, 1, 0), 180, .8, (1280, 720), 0),
    "behind a goal, off centre": ((.4, -1.3, 1.5), (0, 1, 0), 4, .8, (1280, 720), 0),
    "behind a goal, low": ((0, -1.5, 1.0), (0, 1, 0), 0, .85, (1280, 720), 0),
    "above, table lying across": ((0, -.01, 2.0), (0, 1, 0), 90, 1.0, (1280, 720), 0),
    "above, table upright": ((0, -.01, 2.4), (0, 1, 0), 0, .7, (1280, 720), 0),
    "above, crooked": ((.25, -.3, 2.1), (0, 1, 0), 75, .95, (1280, 720), 0),
    "beside the table, high": ((-.9, 0, 1.8), (1, 0, 0), 0, 1.1, (1280, 720), 0),
    "beside the table, low": ((-1.6, .1, 1.4), (1, 0, 0), 0, 1.1, (1280, 720), 0),
    "beside the table, other side": ((1.2, -.1, 1.6), (-1, 0, 0), 0, 1.1, (1280, 720), 0),
    "corner": ((.9, -1.1, 1.5), (0, 1, 0), 0, .85, (1280, 720), 0),
    "corner, far away": ((-1.4, -1.6, 1.8), (0, 1, 0), 0, 1.2, (1280, 720), 0),
    "zoomed in from far away": ((.2, -2.8, 3.0), (0, 1, 0), 0, 2.0, (1280, 720), 0),
    "wide-angle lens": ((0, -.8, 1.1), (0, 1, 0), 0, .5, (1280, 720), -.12),
    "phone held upright": ((0, -1.2, 1.5), (0, 1, 0), 0, 1.0, (720, 1280), 0),
    "small picture": ((0, -1.25, 1.5), (0, 1, 0), 0, .8, (640, 480), 0),
    "4K": ((.1, -1.25, 1.5), (0, 1, 0), 0, .8, (3840, 2160), 0),
}


def camera(place, up, roll, f, size, k1):
    C = np.array(place, float)
    z = np.array([0, 0, .05]) - C
    z /= np.linalg.norm(z)
    x = np.cross(z, np.array(up, float))
    x /= np.linalg.norm(x)
    a = np.radians(roll)
    R = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]]) @ np.stack([x, np.cross(z, x), z])
    return Camera(np.r_[f, k1, cv2.Rodrigues(R)[0][:, 0], -R @ C], *size)


def draw(c, seed=0):
    r, w, h = np.random.default_rng(seed), c.w, c.h
    im = np.full((h, w, 3), (44, 46, 52), np.float32) + cv2.resize(r.normal(0, 9, (h // 20, w // 20, 3)).astype(np.float32), (w, h))
    im = np.clip(im, 0, 255).astype(np.uint8)
    W, F, L, z = P["wall_width"] / 2, P["field_width"] / 2, P["field_length"] / 2, P["rail_height"]

    def poly(Q, col):
        q = [np.array(a, float) + (np.array(b, float) - np.array(a, float)) * t for a, b in zip(Q, Q[1:] + Q[:1]) for t in np.linspace(0, 1, 12, endpoint=False)]
        cv2.fillPoly(im, [(c.project(np.array(q)) * 16).round().astype(np.int32)], col, cv2.LINE_AA, 4)

    def flat(x0, x1, y0, y1, z, col):
        poly([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], col)
    flat(-W, W, -L - .12, L + .12, 0, (120, 165, 205))
    flat(-F, F, -L, L, 0, (120, 140, 100))
    for s in (-1, 1):
        poly([(s * F, -L - .1, 0), (s * W, -L - .1, z), (s * W, L + .1, z), (s * F, L + .1, 0)], (130, 175, 215))
        poly([(-.1, s * (L + .004), 0), (.1, s * (L + .004), 0), (.1, s * (L + .1), .02), (-.1, s * (L + .1), .02)], (150, 90, 40))
    for i in range(8):                                       # shadows, rods, shirts
        y = rod_y(i, P)
        flat(-F, F, y + .05, y + .062, 0, (85, 100, 72))
    for i in range(8):
        y, q, slide = rod_y(i, P), P["rods"][i], r.uniform(-.05, .05)
        flat(-.62, .62, y - .0085, y + .0085, P["rod_height"], (120, 120, 125))
        flat(-.62, .62, y - .004, y + .005, P["rod_height"], (235, 238, 240))
        for k in range(q["figures"]):
            x = slide + (k - (q["figures"] - 1) / 2) * q["pitch"]
            flat(x - .014, x + .014, y - .012, y + .012, .1, (200, 110, 50) if q["side"] == "L" else (50, 50, 200))
    for s in (-1, 1):
        flat(s * W, s * (W + .055), -L - .16, L + .16, z, (25, 30, 215))
    return np.clip(cv2.GaussianBlur(im, (3, 3), 0) + r.normal(0, 4, im.shape), 0, 255).astype(np.uint8)


def main(folder=None):
    from foos.source import shrink
    ok = 0
    for name, v in VIEWS.items():
        im = draw(camera(*v))
        if folder:
            cv2.imwrite(os.path.join(folder, name.replace(" ", "_").replace(",", "") + ".jpg"), im)
        t = time.time()
        try:
            cam, err, turn, wide = find([shrink(im)], P)
        except CalibrationError as x:
            print("  %-30s NOT FOUND: %s" % (name, x))
            continue
        off = min(np.linalg.norm(cam.centre - np.array(v[0]) * [s, s, 1]) for s in (1, -1))      # the table is symmetrical
        ok += off < .15
        print("  %-30s turned %3d   %.2f px   camera %3.0f cm off   %.1f s" % (name, turn, err, 100 * off, time.time() - t))
    print("%d of %d" % (ok, len(VIEWS)))


if __name__ == "__main__":
    main(*sys.argv[1:2])
