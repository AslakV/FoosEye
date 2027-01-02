"""What the user has chosen, and where everything is kept.

  HOME   settings.json, speed.log and the profile of the window
  FILMS  games, downloads and results: big files

Started from the source code both are the folder of the program, as always. An installed FoosEye must keep nothing there, because every
update replaces that folder. Then HOME is AppData\\Local\\FoosEye, and FILMS is FoosEye in the folder "Videos" of the user. (The installer
must put the program itself somewhere else.) FOOSEYE_HOME puts both in a folder of your choice.
"""
import json, os, sys, threading
from .overlay import ANALYTICS, DEFAULT


def places(installed=None, own=None):
    """-> (HOME, FILMS)"""
    own = own or os.environ.get("FOOSEYE_HOME")
    if own:
        return os.path.abspath(own), os.path.abspath(own)
    if not (getattr(sys, "frozen", False) if installed is None else installed):
        p = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
        return p, p
    user = os.path.expanduser("~")
    if os.name == "nt":
        return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.join(user, "AppData", "Local"), "FoosEye"), os.path.join(videos() or os.path.join(user, "Videos"), "FoosEye")
    if sys.platform == "darwin":
        return os.path.join(user, "Library", "Application Support", "FoosEye"), os.path.join(user, "Movies", "FoosEye")
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(user, ".local", "share"), "FoosEye"), os.path.join(user, "Videos", "FoosEye")


def videos():
    """On Windows the folder "Videos" can have been moved, so ask for it. (Not "Documents": that is often copied to OneDrive.)"""
    try:
        import ctypes
        import uuid
        w, p = uuid.UUID("{18989B1D-99B5-455B-841C-AB7C74E4DDFC}"), ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.c_char_p(w.bytes_le), 0, None, ctypes.byref(p)):
            return None
        s = p.value
        ctypes.windll.ole32.CoTaskMemFree(p)
        return s
    except Exception:
        return None


HOME, FILMS = places()
FILE = os.path.join(HOME, "settings.json")

START = dict(
    games=os.path.join(FILMS, "games"), downloads=os.path.join(FILMS, "downloads"),
    save=True,                                               # keep every match
    quality=1,                                               # of the saved video: 0 small, 1 normal, 2 best
    delay=1.0,                                               # seconds that the outgoing picture is behind, so that everything is known in time
    fps=30, height=1080,                                     # of the outgoing picture
    look=dict(DEFAULT), look_analytics=dict(ANALYTICS),       # the switches of both views
    preview=dict(live=True, analytics=True),                 # show the picture inside the window?
    names=dict(red="", blue=""), title="", place="left", limit=15,
    replay=dict(rate=.4, before=2.4, after=.7), breaks=False, breaks_analytics=False,          # breaks: statistics on the screen between two games
    every="after",                                           # pictures that were skipped because the computer was too slow: "after" the match measure the saved game again,
                                                             # "all": skip none in a video file, even if it then plays slower, "skip": leave them out
    recent=[], port=8400, exposure=None, focus=None, size="", theme="auto")


class Settings(dict):
    def __init__(self, file=FILE):
        super().__init__(json.loads(json.dumps(START)))
        self.file, self.lock = file, threading.Lock()
        try:
            with open(file, encoding="utf-8") as fh:
                old = json.load(fh)
            for k, v in old.items():
                if k in START:
                    self[k] = dict(self[k], **v) if isinstance(self[k], dict) else v
            if isinstance(self["every"], bool):              # until 28 December 2026 it was only on or off
                self["every"] = "all" if self["every"] else "after"
        except (OSError, ValueError):
            pass

    def save(self):
        with self.lock:
            try:
                os.makedirs(os.path.dirname(self.file), exist_ok=True)
                with open(self.file + ".tmp", "w", encoding="utf-8") as fh:
                    json.dump(self, fh, indent=1, ensure_ascii=False)
                os.replace(self.file + ".tmp", self.file)
            except OSError:
                pass                                         # a program folder that cannot be written to is no reason to stop
