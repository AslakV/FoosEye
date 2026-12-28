"""What the user has chosen. Kept in settings.json beside the program, games go to the folder "games" there."""
import json, os, threading
from .overlay import ANALYTICS, DEFAULT

HOME = os.environ.get("FOOSEYE_HOME") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
FILE = os.path.join(HOME, "settings.json")

START = dict(
    games=os.path.join(HOME, "games"), downloads=os.path.join(HOME, "downloads"),
    save=True,                                               # keep every match
    quality=1,                                               # of the saved video: 0 small, 1 normal, 2 best
    delay=1.0,                                               # seconds that the outgoing picture is behind, so that everything is known in time
    fps=30, height=1080,                                     # of the outgoing picture
    look=dict(DEFAULT), look_analytics=dict(ANALYTICS),       # the switches of both views
    preview=dict(live=True, analytics=True),                 # show the picture inside the window?
    names=dict(red="", blue=""), title="", place="left", limit=15,
    replay=dict(rate=.4, before=2.4, after=.7), breaks=False, breaks_analytics=False,          # breaks: statistics on the screen between two games
    every=False,                                             # a video file: measure every picture, even if it then plays slower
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
        except (OSError, ValueError):
            pass

    def save(self):
        with self.lock:
            try:
                with open(self.file + ".tmp", "w", encoding="utf-8") as fh:
                    json.dump(self, fh, indent=1, ensure_ascii=False)
                os.replace(self.file + ".tmp", self.file)
            except OSError:
                pass                                         # a program folder that cannot be written to is no reason to stop
