"""Sharp text for the outgoing picture. Every word is drawn once and then kept."""
import os
from functools import lru_cache
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))


@lru_cache(64)
def font(size, bold=True):
    return ImageFont.truetype(os.path.join(HERE, "fonts", "Poppins-%s.ttf" % ("Bold" if bold else "Medium")), size)


@lru_cache(800)
def word(s, size, colour=(255, 255, 255), bold=True):
    """-> small picture with transparency (blue, green, red, alpha), as high as a line of this size"""
    f = font(size, bold)
    a, d = f.getmetrics()
    w = int(np.ceil(f.getlength(s))) + 2
    m = Image.new("L", (max(w, 1), a + d), 0)
    ImageDraw.Draw(m).text((1, 0), s, font=f, fill=255)
    m = np.asarray(m)
    o = np.zeros(m.shape + (4,), np.uint8)
    o[..., :3] = colour
    o[..., 3] = m
    return o


def width(s, size, bold=True):
    return word(s, size, bold=bold).shape[1]


def paste(im, p, x, y, alpha=1.0):
    """Puts a picture with transparency on another one. Parts outside are cut off."""
    x, y, (h, w) = int(round(x)), int(round(y)), p.shape[:2]
    H, W = im.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1 or alpha <= 0:
        return
    p = p[y0 - y:y1 - y, x0 - x:x1 - x]
    a = p[..., 3:].astype(np.uint16)
    if alpha < 1:
        a = (a * int(256 * alpha)) >> 8
    part = im[y0:y1, x0:x1]
    im[y0:y1, x0:x1] = ((p[..., :3] * a + part * (255 - a) + 127) // 255).astype(np.uint8)


def put(im, s, x, y, size, colour=(255, 255, 255), bold=True, align="left", alpha=1.0):
    """Text with its middle at the height y"""
    p = word(str(s), int(size), tuple(colour), bold)
    paste(im, p, x - (p.shape[1] if align == "right" else p.shape[1] / 2 if align == "centre" else 0), y - p.shape[0] / 2, alpha)
    return p.shape[1]


@lru_cache(300)
def _mask(w, h, r):
    s = 4
    m = np.zeros((h * s, w * s), np.uint8)
    q = min(r, h // 2, w // 2) * s
    cv2.rectangle(m, (q, 0), (w * s - q - 1, h * s - 1), 255, -1)
    cv2.rectangle(m, (0, q), (w * s - 1, h * s - q - 1), 255, -1)
    for x in (q, w * s - q - 1):
        for y in (q, h * s - q - 1):
            cv2.circle(m, (x, y), q, 255, -1)
    return cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA)


@lru_cache(300)
def _panel(w, h, r, colour, alpha):
    o = np.zeros((h, w, 4), np.uint8)
    o[..., :3] = colour
    o[..., 3] = (_mask(w, h, r).astype(np.uint16) * alpha) >> 8
    return o


def panel(im, x, y, w, h, colour, alpha=1.0, r=10, see=1.0):
    """A rounded box. see: how solid it is"""
    if w >= 1 and h >= 1:
        paste(im, _panel(int(round(w)), int(round(h)), int(r), tuple(colour), int(round(256 * see))), x, y, alpha)
