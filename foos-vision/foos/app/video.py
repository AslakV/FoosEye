"""Writing video with ffmpeg: small files that play everywhere."""
import os, queue, re, shutil, subprocess, threading
import cv2
import numpy as np

QUIET = dict(creationflags=0x08000000) if os.name == "nt" else {}      # no black window on Windows
ALONE = dict(creationflags=0x08000200) if os.name == "nt" else dict(start_new_session=True)      # Ctrl+C ends the program, not the video it is still writing
_exe = _codec = None


def ffmpeg():
    """The ffmpeg program: the installed one, or the one that comes with the package imageio-ffmpeg. None if there is none."""
    global _exe
    if _exe is None:
        _exe = shutil.which("ffmpeg") or ""
        if not _exe:
            try:
                import imageio_ffmpeg
                _exe = imageio_ffmpeg.get_ffmpeg_exe()
            except Exception:
                pass
    return _exe or None


def run(args, wait=600):
    return subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-y"] + args, stdin=subprocess.DEVNULL, capture_output=True, timeout=wait, **QUIET)


def codec():
    """The first encoder that really works here. The graphics card does it nearly for free, else the processor."""
    global _codec
    if _codec is None and ffmpeg():
        for c in ("h264_nvenc", "h264_qsv", "h264_amf", "libx264", "libopenh264", "mpeg4"):
            try:
                if run(["-f", "lavfi", "-i", "color=c=gray:s=640x360:r=30:d=0.2", "-pix_fmt", "yuv420p", "-c:v", c, "-f", "null", "-"], 20).returncode == 0:
                    _codec = c
                    break
            except subprocess.TimeoutExpired:
                pass
    return _codec


def quality(c, q, fps):
    """q: 0 small, 1 normal, 2 best. A key picture every 2 seconds, so that one can jump around."""
    g = ["-g", str(int(round(fps * 2))), "-bf", "0"]
    v = (30, 25, 20)[q]
    return {"h264_nvenc": ["-preset", "p4", "-rc", "vbr", "-cq", str(v + 3), "-b:v", "0"], "h264_qsv": ["-preset", "faster", "-global_quality", str(v)],
            "h264_amf": ["-quality", "speed", "-rc", "cqp", "-qp_i", str(v), "-qp_p", str(v + 2)], "libx264": ["-preset", "veryfast", "-crf", str(v)],
            "libopenh264": ["-b:v", ("3M", "6M", "12M")[q]], "mpeg4": ["-q:v", ("7", "5", "3")[q]]}[c] + g


class Writer:
    """Takes pictures (blue, green, red) and writes them as video in its own thread. If the computer cannot follow,
    live pictures are left out instead of waiting: put() says whether the picture was taken."""
    def __init__(self, path, w, h, fps, q=1, out=("-movflags", "+faststart"), wait=False, room=45):
        if not codec():
            raise RuntimeError("No ffmpeg found. Install it with: pip install imageio-ffmpeg")
        self.path, self.w, self.h, self.wait, self.n = path, w // 2 * 2, h // 2 * 2, wait, 0
        c = codec()
        self.p = subprocess.Popen([ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (self.w, self.h),
                                   "-r", "%.4f" % fps, "-i", "-", "-an", "-pix_fmt", "yuv420p", "-c:v", c] + quality(c, q, fps) + list(out) + [path],
                                  stdin=subprocess.PIPE, stderr=subprocess.PIPE, **ALONE)
        self.q, self.error = queue.Queue(room), None
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def _loop(self):
        while True:
            f = self.q.get()
            if f is None:
                return
            if self.error:
                continue
            try:
                if isinstance(f, (bytes, tuple)):            # compressed picture
                    f = cv2.imdecode(np.frombuffer(f, np.uint8), 1)
                if f.shape[1] != self.w or f.shape[0] != self.h:
                    f = cv2.resize(f, (self.w, self.h), interpolation=cv2.INTER_AREA)
                self.p.stdin.write(np.ascontiguousarray(f).data)
            except (OSError, ValueError) as x:
                self.error = (self.p.stderr.read() or str(x).encode()).decode("utf-8", "replace")[-300:]

    def put(self, f):
        if self.error:
            return False
        try:
            self.q.put(f, block=self.wait, timeout=30 if self.wait else None)
            self.n += 1
            return True
        except queue.Full:
            return False

    def close(self):
        """Finish the file. -> its path, or None if it failed"""
        self.q.put(None)
        self.th.join(120)
        try:
            self.p.stdin.close()
        except OSError:
            pass
        self.p.wait(120)
        return self.path if not self.error and self.p.returncode == 0 else None


def join(parts, out, stretch=1.0):
    """Puts pieces (.ts) behind each other without changing the pictures. stretch: how much slower it must play"""
    lst = out + ".txt"
    with open(lst, "w", encoding="utf-8") as fh:
        fh.writelines("file '%s'\n" % os.path.abspath(p).replace("\\", "/").replace("'", "'\\''") for p in parts)
    r = run(["-itsscale", "%.6f" % stretch, "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", out], 1800)
    os.remove(lst)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
    return out


def clean(name):
    """A name that every computer accepts for a file"""
    return re.sub(r"[^\w.\- ]+", "", str(name)).strip().replace(" ", "_") or "game"
