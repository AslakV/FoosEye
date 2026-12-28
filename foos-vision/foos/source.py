"""Where the pictures come from: any camera, any network stream, any video file.

Nothing here depends on a certain camera. Size, frame rate and position are taken as they come:
the picture is only turned and made smaller if needed, and the time of every picture is measured.
"""
import os, queue, threading, time
from collections import deque
import cv2
import numpy as np

BIGGEST = 1920                                               # wider pictures are made smaller: more detail does not help


class SourceError(RuntimeError):
    pass


def is_live(name):
    """A number is a camera, an address is a stream (unless it ends like a file), anything else is a file."""
    n = str(name).lower()
    if n.isdigit() or n.startswith("/dev/video"):
        return True
    return "://" in n and not n.split("?")[0].endswith((".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v"))


def shrink(frame, turn=0):
    if turn:
        frame = cv2.rotate(frame, {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[turn])
    if frame.ndim == 2:
        frame = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    elif frame.shape[2] == 4:
        frame = frame[..., :3]
    w = frame.shape[1]
    if w > BIGGEST:
        frame = cv2.resize(frame, (BIGGEST, round(frame.shape[0] * BIGGEST / w / 2) * 2), interpolation=cv2.INTER_AREA)
    return frame


class Clock:
    """Gives every live picture a steady time. Pictures arrive a little early or late, over a network even in
    bursts, but the camera takes them at a constant pace."""
    def __init__(self):
        self.a = deque(maxlen=240)
        self.n, self.last, self.step = 0, -1.0, 1 / 30

    def __call__(self, now):
        self.n += 1
        self.a.append((self.n, now))
        if len(self.a) < 30:
            t = now
        else:
            q = np.array(self.a)
            step = float(np.clip((q[-1, 1] - q[0, 1]) / (len(q) - 1), 1 / 250, 1 / 5))
            late = q[:, 1] - (q[:, 0] - self.n) * step       # when would each one have arrived at an exact pace?
            t, self.step = float(np.percentile(late, 20)), step
            if abs(t - now) > max(.5, 8 * step):             # the stream had stopped: start again
                self.a.clear()
                t = now
        self.last = t = max(t, self.last + 1e-3)
        return t


class Live:
    """A webcam, capture card or network stream, read in its own thread so that nothing is lost while a picture is
    being worked on. Reconnects by itself."""
    def __init__(self, name, size=None, fps=None, exposure=None, focus=None, find=None, paced=False):
        """find: a function that gives the address of a stream anew, for addresses that expire (YouTube). paced: the stream
        comes in big pieces (HLS), so the pictures are taken at the pace of their own clock."""
        self.find, self.paced = find, paced or str(name).split("?")[0].endswith(".m3u8")
        self.name = int(name) if str(name).isdigit() else name
        self.size, self.want, self.exposure, self.focus = size, fps, exposure, focus
        self.net = isinstance(self.name, str) and "://" in self.name
        self.cap = self._open()
        if self.cap is None:
            raise SourceError("Could not open %s. Try python run.py --list to see the cameras." % name)
        self.q, self.t0, self.on, self.clock, self.error = deque(maxlen=90), time.perf_counter(), True, Clock(), None
        threading.Thread(target=self._loop, daemon=True).start()

    def _open(self):
        if self.net:
            if self.find and getattr(self, "cap", None) is not None:
                try:
                    self.name = self.find()
                except Exception:
                    return None
            os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp|fflags;nobuffer|flags;low_delay")
            cap = cv2.VideoCapture(self.name, cv2.CAP_FFMPEG)
            if not cap.isOpened():
                cap = cv2.VideoCapture(self.name)
            return cap if cap.isOpened() else None
        for api in ((cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY) if os.name == "nt" else (cv2.CAP_ANY,)):
            for packed in (True, False):                     # most USB cameras reach full size and speed only with MJPG
                cap = cv2.VideoCapture(self.name, api)
                if not cap.isOpened():
                    break
                if packed:
                    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
                self._best(cap)
                if any(cap.read()[0] for _ in range(10)):
                    return cap
                cap.release()
        return None

    def _best(self, cap):
        """Ask for the wanted size and speed, or else for 1080p at the highest speed the camera offers."""
        w, h = self.size or (1920, 1080)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        cap.set(cv2.CAP_PROP_FPS, self.want or 60)
        if not self.want and not 1 < cap.get(cv2.CAP_PROP_FPS) < 400:
            cap.set(cv2.CAP_PROP_FPS, 30)
        if self.focus is not None:
            cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
            cap.set(cv2.CAP_PROP_FOCUS, self.focus)
        if self.exposure is not None:
            cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, .25 if os.name == "nt" else 1)
            cap.set(cv2.CAP_PROP_EXPOSURE, self.exposure)

    def _loop(self):
        bad, base = 0, None
        while self.on:
            ok, f = self.cap.read()
            if ok and f is not None:
                bad = 0
                if self.paced:
                    p, now = self.cap.get(cv2.CAP_PROP_POS_MSEC) / 1000, time.perf_counter() - self.t0
                    if base is None or not -.5 < base + p - now < 4 or p <= 0:
                        base = now - p                       # first picture, or the stream had stopped
                    time.sleep(max(0, base + p - now))
                    self.q.append((max(base + p, self.clock.last + 1e-3), f))
                    self.clock.last, d = base + p, base + p - self.clock.last
                    self.clock.step += .05 * (min(max(d, 1 / 250), .2) - self.clock.step)
                    continue
                self.q.append((self.clock(time.perf_counter() - self.t0), f))
                continue
            bad += 1
            time.sleep(.02)
            if bad > 100:                                    # two seconds without a picture
                self.error = "no picture, connecting again"
                self.cap.release()
                time.sleep(1)
                c = self._open()
                if c is not None:
                    self.cap, bad, self.error = c, 0, None

    def read(self, wait=30):
        """-> all pictures since the last call, oldest first: [(time, picture), ...]"""
        t = time.perf_counter()
        while not self.q:
            if time.perf_counter() - t > wait:
                raise SourceError("No picture from %s for %d seconds." % (self.name, wait))
            time.sleep(.001)
        out = []
        while self.q:
            out.append(self.q.popleft())
        return out

    @property
    def fps(self):
        return 1 / self.clock.step

    def close(self):
        self.on = False


class VideoFile:
    def __init__(self, path, start=0, seconds=0):
        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            raise SourceError("Could not open " + str(path))
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.fps = self.fps if 1 < self.fps < 500 else 30
        self.start, self.end = start, start + seconds if seconds else 1e12
        self.i = int(start * self.fps)
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, self.i)

    def look_around(self, n=36, span=240.0, tell=lambda part: None):
        """Pictures spread over the coming minutes, for finding the table. tell: how far it is, 0 to 1"""
        N = self.cap.get(cv2.CAP_PROP_FRAME_COUNT)
        a, b = self.i, min(N - 2, self.i + span * self.fps, self.end * self.fps)
        out = []
        for k in range(n):
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, int(a + (b - a) * k / n))
            ok, f = self.cap.read()
            if ok:
                out.append(f)
            tell((k + 1) / n)
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, self.i)
        return out

    def read(self):
        ok, f = self.cap.read()
        t = self.i / self.fps
        self.i += 1
        return (t, f) if ok and t < self.end else None


class Ahead:
    """Reads a file in its own thread, a few pictures ahead. Unpacking them then costs the tracker no time."""
    def __init__(self, src, n=8):
        self.src, self.q, self.on, self.end = src, queue.Queue(n), True, False
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def _loop(self):
        r = 0
        while self.on and r is not None:
            try:
                r = self.src.read()
                r = r and (r[0], shrink(r[1]))
            except Exception:                                # a damaged end of a file is the end
                r = None
            while self.on:
                try:
                    self.q.put(r, timeout=.2)
                    break
                except queue.Full:
                    pass

    def read(self):
        """-> (time, picture), or None at the end"""
        if not self.end:
            r = self.q.get()
            self.end = r is None
            return r

    @property
    def fps(self):
        return self.src.fps

    def close(self):
        self.on = False
        self.th.join(3)


def cameras(n=8):
    """Which cameras are there? -> list of (number, width, height, frames per second)"""
    out = []
    for i in range(n):
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY)
        if cap.isOpened():
            ok, f = cap.read()
            if ok:
                out.append((i, f.shape[1], f.shape[0], cap.get(cv2.CAP_PROP_FPS)))
        cap.release()
    return out
