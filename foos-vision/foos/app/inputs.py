"""Where the pictures come from: a camera, any video file, or a link (YouTube, Facebook, Twitch, a network camera ...).

A recorded video behind a link is first saved to the folder "downloads", because it is looked at from several places.
A live stream is watched directly. Use links only for your own videos, or if the owner allows it.
"""
import os, re, subprocess, sys, tempfile
from ..source import Live, SourceError, VideoFile, is_live
from .video import QUIET

FILES = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".mpg", ".mpeg", ".wmv", ".ts", ".flv", ".3gp", ".mts", ".m2ts")
PICK = "bv*[height<=1080][vcodec^=avc1]/bv*[height<=1080][vcodec^=vp]/bv*[height<=1080]/b[height<=1080]/b"
PICK_LIVE = "b[height<=1080][protocol*=m3u8]/bv*[height<=1080]/b[height<=1080]/b"


def kind(name):
    """camera, file, stream (can be opened as it is) or link (needs yt-dlp to find the video behind the page)"""
    n = str(name).strip()
    if n.isdigit() or n.startswith("/dev/video"):
        return "camera"
    if "://" not in n:
        return "file"
    end = n.lower().split("?")[0]
    if not n.lower().startswith("http") or end.endswith((".m3u8", ".mjpg", ".mjpeg", ".cgi", "/video", "/stream")):
        return "stream"
    return "file" if end.endswith(FILES) else "link"


def begins(url):
    """Seconds, if the link says where to start: ...&t=15507s, ...?t=1h2m3s"""
    m = re.search(r"[?&#](?:t|start)=(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?(?:&|$)", str(url))
    return sum(int(v or 0) * k for v, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def options(**more):
    """What every call of yt-dlp gets. YouTube pages need a small JavaScript program (deno), which comes with requirements-extra.txt."""
    o = dict(quiet=True, no_warnings=True, noplaylist=True, **more)
    try:
        import deno
        o["js_runtimes"] = {"deno": {"path": str(deno.find_deno_bin())}}
    except Exception:
        pass                                                     # then yt-dlp looks for it on the computer
    return o


def look_up(url):
    """What is behind a link? -> dict from yt-dlp"""
    try:
        import yt_dlp
    except ImportError:
        raise SourceError("Links need a few more packages. Install them with: pip install -r requirements-extra.txt")
    try:
        with yt_dlp.YoutubeDL(options()) as y:
            q = y.extract_info(url, download=False, process=False)
            if q.get("_type") in ("url", "url_transparent"):
                q = y.extract_info(q["url"], download=False, process=False)
            return q
    except Exception as x:
        raise SourceError("The link could not be opened: %s" % str(x).replace("ERROR: ", "")[:200])


def live_address(url):
    import yt_dlp
    with yt_dlp.YoutubeDL(options(format=PICK_LIVE)) as y:
        q = y.extract_info(url, download=False)
        return q.get("url") or q["requested_formats"][0]["url"]


def fetch(url, folder, tell=lambda s, part=None, more="": None):
    """Saves a recorded video. -> its path. What is there already is not loaded again.
    tell(what, part, more): part = how far it is, 0 to 1"""
    import yt_dlp
    os.makedirs(folder, exist_ok=True)

    def hook(d):
        if d["status"] == "downloading":
            a, b = d.get("downloaded_bytes") or 0, d.get("total_bytes") or d.get("total_bytes_estimate")
            size = lambda v: "%.1f GB" % (v / 1e9) if (b or a) > 1e9 else "%.0f MB" % (v / 1e6)
            eta = d.get("eta")
            left = "" if not b or not eta else ", about %d min left" % round(eta / 60) if eta > 90 else ", less than 2 min left"
            tell("Loading the video", a / b if b else None, (size(a) + (" of " + size(b) if b else "") + left))
    o = options(noprogress=True, format=PICK, outtmpl=os.path.join(folder, "%(title).80B [%(id)s].%(ext)s"), windowsfilenames=True, progress_hooks=[hook])
    try:
        with yt_dlp.YoutubeDL(o) as y:
            q = y.extract_info(url, download=True)
            return (q.get("requested_downloads") or [{}])[0].get("filepath") or y.prepare_filename(q)
    except Exception as x:
        raise SourceError("The video could not be saved: %s" % str(x).replace("ERROR: ", "")[:200])


def open_source(name, st, start=0, seconds=0, tell=lambda s, part=None, more="": None, called=lambda title: None):
    """-> (source, is it live?, short name). called: told the title behind a link as soon as it is known"""
    name, k = str(name).strip().strip('"'), kind(name)
    if k == "link":
        tell("Looking at the link")
        q = look_up(name)
        called(q.get("title") or "")
        if q.get("is_live") or q.get("live_status") == "is_live":
            return Live(live_address(name), find=lambda: live_address(name), paced=True), True, q.get("title") or name
        link, name, title = name, fetch(name, st["downloads"], tell), q.get("title")
        return VideoFile(name, start or begins(link), seconds), False, title or os.path.basename(name)
    if k == "file":
        if "://" not in name and not os.path.exists(name):
            raise SourceError("There is no file %s" % name)
        return VideoFile(name, start, seconds), False, os.path.splitext(os.path.basename(name.split("?")[0]))[0]
    size = tuple(int(v) for v in st["size"].split("x")) if st.get("size") else None
    assert is_live(name)
    return Live(name, size, None, st.get("exposure"), st.get("focus")), True, "Camera %s" % name if k == "camera" else name.split("@")[-1]


def ask(what="file", title="Choose a video"):
    """The normal window of the computer for choosing a file or folder. -> path, or None. It runs as its own small program,
    because such a window must not be opened from a thread: FoosEye starts itself with --ask, see asked() in window.py"""
    f, name = tempfile.mkstemp(prefix="fooseye-", suffix=".txt")
    os.close(f)
    try:
        me = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "fooseye.py"))]
        if subprocess.run(me + ["--ask", what, title, name, " ".join("*" + e for e in FILES)], capture_output=True, **QUIET).returncode:
            raise SourceError("The window for choosing a file could not be opened. Type the path instead.")
        with open(name, encoding="utf-8") as fh:
            return fh.read().strip() or None
    finally:
        os.remove(name)
