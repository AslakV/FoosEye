"""FoosEye: watches table football and tells what happens."""
import hashlib, os

VERSION = "2026.12.28"           # is written into every saved game. Change it when something new or something better is measured


def program():
    """The version, and a short sign for exactly this code: two games with the same sign were measured by the same program"""
    here, h = os.path.dirname(os.path.abspath(__file__)), hashlib.md5()
    for f in sorted(os.listdir(here)):
        if f.endswith((".py", ".json")):
            with open(os.path.join(here, f), "rb") as fh:
                h.update(fh.read().replace(b"\r\n", b"\n"))
    return "%s %s" % (VERSION, h.hexdigest()[:8])
