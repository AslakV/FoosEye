"""Opens the window: Edge or Chrome without the browser around it. They are on every Windows computer, so nothing must be installed."""
import os, shutil, subprocess, sys, webbrowser


def browser():
    if os.environ.get("FOOSEYE_BROWSER"):
        return os.environ["FOOSEYE_BROWSER"]
    if os.name == "nt":
        for base in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData"):
            for p in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe"):
                f = os.path.join(os.environ.get(base, ""), p)
                if os.path.isfile(f):
                    return f
    if sys.platform == "darwin":
        for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"):
            if os.path.isfile(p):
                return p
    return next((shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge") if shutil.which(n)), None)


def show(url, home):
    """-> the running window (wait() returns when it is closed), or None if it opened in the normal browser"""
    b = browser()
    if b:
        try:
            return subprocess.Popen([b, "--app=" + url, "--user-data-dir=" + os.path.join(home, ".window"), "--window-size=1500,940", "--no-first-run", "--no-default-browser-check",
                                     "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--autoplay-policy=no-user-gesture-required"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
    webbrowser.open(url)
    return None


def until_closed(w, cmd):
    """Waits until the window was closed. The program behind it does not tell that reliably: it can hand the page to another
    one and end at once, or stay after the window is gone. So it counts how long the page has not asked for anything."""
    silent, before = 0, 0
    while not cmd.quit.wait(1):
        silent, before = 0 if cmd.seen != before else silent + 1, cmd.seen
        if silent > (8 if w.poll() is not None and before else 90):
            return cmd.quit.set()


def asked(what, title, answer, films):
    """The small program behind inputs.ask(). It writes the path into the file answer: an installed program has no other way to say it"""
    import tkinter
    from tkinter import filedialog as d
    r = tkinter.Tk()
    r.withdraw()
    r.attributes("-topmost", True)
    v = d.askdirectory(title=title) if what == "folder" else d.askopenfilename(title=title, filetypes=[("Video", films), ("All files", "*.*")])
    with open(answer, "w", encoding="utf-8") as fh:
        fh.write(v or "")
