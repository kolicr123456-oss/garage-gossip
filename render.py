"""Car-skit factory renderer.
Usage: python3 render.py episodes/ep01.json [out.mp4] [--still SECONDS]
Produces a 1080x1920 30fps YouTube Short with voices, captions, music, SFX."""
import json
import zlib
import math
import os
import subprocess
import sys

import cairocffi as cairo
import numpy as np
import soundfile as sf

import audio
from cast import CAST

W, H, FPS = 1080, 1920, 30
GROUND = 1610          # y where tyres touch
CAP_Y = 860            # caption baseline centre
CAP_FONT = "Archivo Black"
UI_FONT = "Archivo Black"
ENERGY_SPEED = float(os.environ.get("ENERGY_SPEED", "1.2"))
CHANNEL = os.environ.get("CHANNEL_TAG", "@GarageGossip")

EMO = {  # brow_angle, brow_raise, lid_top, lid_bottom, pupil_scale, mouth_base, shake
    "neutral": (0.0, 0.0, 0.12, 0.0, 1.0, 0.0, 0),
    "smug":    (-0.15, -0.01, 0.48, 0.0, 1.0, 0.0, 0),
    "angry":   (0.45, -0.02, 0.30, 0.0, 0.9, 0.0, 1),
    "shocked": (-0.25, 0.05, 0.0, 0.0, 0.55, 0.45, 0),
    "sad":     (-0.45, 0.01, 0.35, 0.0, 1.0, 0.0, 0),
    "happy":   (-0.15, 0.03, 0.05, 0.32, 1.0, 0.1, 0),
    "panic":   (-0.5, 0.05, 0.0, 0.0, 0.5, 0.35, 2),
    "tired":   (0.05, -0.02, 0.58, 0.0, 1.0, 0.0, 0),
    "dead":    (0.0, -0.02, 0.6, 0.0, 0.0, 0.0, 0),
    "proud":   (-0.2, 0.03, 0.30, 0.15, 1.0, 0.05, 0),
}


# ============================================================ drawing utils
from collections import namedtuple
TE = namedtuple("TE", "x_bearing y_bearing width height x_advance y_advance")


def te(cr, txt):
    return TE(*cr.text_extents(txt))


def rrect(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def shade(c, k):
    return tuple(max(0, min(1, v * k)) for v in c)


def ellipse(cr, cx, cy, rx, ry):
    cr.save()
    cr.translate(cx, cy)
    cr.scale(rx, ry)
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()


def vgrad(cr, y0, y1, stops):
    g = cairo.LinearGradient(0, y0, 0, y1)
    for o, c in stops:
        g.add_color_stop_rgba(o, *c) if len(c) == 4 else g.add_color_stop_rgb(o, *c)
    return g


def volume(cr, x0, x1, y0, y1, strength=1.0):
    """Shade the current path (preserved) so it reads as a rounded 3D surface lit from the top-left."""
    g = cairo.LinearGradient(x0, 0, x1, 0)
    g.add_color_stop_rgba(0.0, 0, 0, 0, 0.30 * strength)
    g.add_color_stop_rgba(0.18, 0, 0, 0, 0.05 * strength)
    g.add_color_stop_rgba(0.40, 1, 1, 1, 0.10 * strength)
    g.add_color_stop_rgba(0.75, 0, 0, 0, 0.04 * strength)
    g.add_color_stop_rgba(1.0, 0, 0, 0, 0.38 * strength)
    cr.set_source(g); cr.fill_preserve()
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgba(0.0, 1, 1, 1, 0.28 * strength)
    g.add_color_stop_rgba(0.22, 1, 1, 1, 0.0)
    g.add_color_stop_rgba(0.70, 0, 0, 0, 0.0)
    g.add_color_stop_rgba(1.0, 0, 0, 0, 0.30 * strength)
    cr.set_source(g); cr.fill_preserve()


# ============================================================ backgrounds
def bg_parking_lot(cr, rng):
    cr.set_source(vgrad(cr, 0, 1200, [(0, (0.42, 0.70, 0.95)), (1, (0.85, 0.93, 1.0))]))
    cr.paint()
    ellipse(cr, 860, 330, 90, 90); cr.set_source_rgba(1, 0.97, 0.75, 1); cr.fill()
    for x, w, h in [(0, 220, 420), (200, 160, 300), (340, 260, 520), (580, 180, 360), (740, 340, 460)]:
        cr.set_source_rgb(0.55, 0.62, 0.72); cr.rectangle(x, 1200 - h, w, h); cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.35)
        for wy in range(int(1200 - h + 30), 1180, 60):
            for wx in range(x + 20, x + w - 30, 50):
                cr.rectangle(wx, wy, 24, 30); cr.fill()
    cr.set_source(vgrad(cr, 1200, H, [(0, (0.38, 0.40, 0.44)), (1, (0.22, 0.23, 0.26))]))
    cr.rectangle(0, 1200, W, H - 1200); cr.fill()
    cr.set_source_rgb(0.62, 0.62, 0.60); cr.rectangle(0, 1190, W, 22); cr.fill()
    cr.set_source_rgba(1, 1, 1, 0.85); cr.set_line_width(10)
    for x in (-200, 160, 540, 920, 1280):
        cr.move_to(540 + (x - 540) * 0.35, 1215); cr.line_to(x, H); cr.stroke()
    # lamp post
    cr.set_source_rgb(0.25, 0.27, 0.3); cr.rectangle(60, 700, 16, 520); cr.fill()
    rrect(cr, 30, 680, 110, 30, 12); cr.fill()


def bg_snow_lot(cr, rng):
    cr.set_source(vgrad(cr, 0, 1200, [(0, (0.06, 0.09, 0.22)), (1, (0.25, 0.32, 0.55))]))
    cr.paint()
    ellipse(cr, 200, 300, 70, 70); cr.set_source_rgba(0.95, 0.95, 1, 1); cr.fill()
    for x, w, h in [(0, 260, 460), (240, 200, 340), (420, 280, 560), (680, 160, 300), (820, 260, 480)]:
        cr.set_source_rgb(0.12, 0.15, 0.28); cr.rectangle(x, 1200 - h, w, h); cr.fill()
        for wy in range(int(1200 - h + 30), 1180, 60):
            for wx in range(x + 20, x + w - 30, 50):
                if rng.random() < 0.45:
                    cr.set_source_rgba(1, 0.85, 0.45, 0.9); cr.rectangle(wx, wy, 24, 30); cr.fill()
        cr.set_source_rgb(0.92, 0.95, 1); rrect(cr, x - 4, 1200 - h - 10, w + 8, 22, 10); cr.fill()
    cr.set_source(vgrad(cr, 1200, H, [(0, (0.80, 0.86, 0.96)), (1, (0.62, 0.70, 0.86))]))
    cr.rectangle(0, 1200, W, H - 1200); cr.fill()
    cr.set_source_rgba(1, 1, 1, 0.6)
    for _ in range(40):
        ellipse(cr, rng.uniform(0, W), rng.uniform(1230, H), rng.uniform(40, 140), rng.uniform(8, 20)); cr.fill()


def bg_garage(cr, rng):
    cr.set_source(vgrad(cr, 0, 1250, [(0, (0.55, 0.50, 0.46)), (1, (0.70, 0.65, 0.58))]))
    cr.paint()
    # roller door
    cr.set_source_rgb(0.78, 0.78, 0.76); cr.rectangle(120, 380, 840, 830); cr.fill()
    cr.set_source_rgba(0, 0, 0, 0.12); cr.set_line_width(6)
    for y in range(420, 1210, 55):
        cr.move_to(120, y); cr.line_to(960, y); cr.stroke()
    cr.set_source_rgb(0.98, 0.78, 0.1)
    for i in range(14):
        cr.move_to(120 + i * 60, 360); cr.line_to(150 + i * 60, 360); cr.line_to(120 + i * 60 + 60, 380); cr.line_to(90 + i * 60 + 60, 380)
    cr.rectangle(120, 355, 840, 25); cr.fill()
    # pegboard tools
    cr.set_source_rgb(0.62, 0.48, 0.32); cr.rectangle(0, 520, 100, 420); cr.fill()
    cr.rectangle(980, 520, 100, 420); cr.fill()
    cr.set_source_rgb(0.2, 0.2, 0.22)
    for x in (20, 60, 1000, 1040):
        rrect(cr, x, 560, 14, 120, 6); cr.fill()
        ellipse(cr, x + 7, 700, 18, 18); cr.fill()
    # hanging lamp
    cr.set_source_rgb(0.1, 0.1, 0.1); cr.set_line_width(4); cr.move_to(540, 0); cr.line_to(540, 160); cr.stroke()
    cr.move_to(470, 230); cr.line_to(610, 230); cr.line_to(570, 160); cr.line_to(510, 160); cr.close_path(); cr.fill()
    g = cairo.RadialGradient(540, 240, 10, 540, 240, 700)
    g.add_color_stop_rgba(0, 1, 0.95, 0.75, 0.45); g.add_color_stop_rgba(1, 1, 0.95, 0.75, 0)
    cr.set_source(g); cr.paint()
    cr.set_source(vgrad(cr, 1210, H, [(0, (0.58, 0.58, 0.56)), (1, (0.40, 0.40, 0.40))]))
    cr.rectangle(0, 1210, W, H - 1210); cr.fill()
    cr.set_source_rgba(0.1, 0.1, 0.1, 0.35)
    for _ in range(6):
        ellipse(cr, rng.uniform(80, 1000), rng.uniform(1300, 1850), rng.uniform(40, 90), rng.uniform(10, 22)); cr.fill()
    # sign
    cr.set_source_rgb(0.85, 0.15, 0.15); rrect(cr, 300, 250, 480, 90, 16); cr.fill()
    cr.select_font_face(UI_FONT); cr.set_font_size(54); cr.set_source_rgb(1, 1, 1)
    e = te(cr, "JOE'S AUTO")
    cr.move_to(540 - e.width / 2 - e.x_bearing, 318); cr.show_text("JOE'S AUTO")


def bg_street(cr, rng):
    cr.set_source(vgrad(cr, 0, 1200, [(0, (0.98, 0.70, 0.45)), (1, (1.0, 0.90, 0.72))]))
    cr.paint()
    for i, (x, w, h, c) in enumerate([(0, 300, 330, (0.85, 0.45, 0.35)), (330, 360, 380, (0.55, 0.7, 0.55)), (720, 360, 340, (0.5, 0.6, 0.8))]):
        cr.set_source_rgb(*c); cr.rectangle(x + 20, 1200 - h, w - 40, h); cr.fill()
        cr.set_source_rgb(*shade(c, 0.6))
        cr.move_to(x, 1200 - h); cr.line_to(x + w / 2, 1200 - h - 150); cr.line_to(x + w, 1200 - h); cr.close_path(); cr.fill()
        cr.set_source_rgb(1, 0.95, 0.75)
        cr.rectangle(x + 60, 1200 - h + 60, 70, 70); cr.fill(); cr.rectangle(x + w - 130, 1200 - h + 60, 70, 70); cr.fill()
        cr.set_source_rgb(*shade(c, 0.5)); cr.rectangle(x + w / 2 - 35, 1200 - 130, 70, 130); cr.fill()
    cr.set_source_rgb(0.55, 0.75, 0.35); cr.rectangle(0, 1195, W, 40); cr.fill()
    cr.set_source_rgb(0.75, 0.75, 0.72); cr.rectangle(0, 1235, W, 30); cr.fill()
    cr.set_source(vgrad(cr, 1265, H, [(0, (0.33, 0.34, 0.37)), (1, (0.2, 0.2, 0.22))]))
    cr.rectangle(0, 1265, W, H - 1265); cr.fill()


def bg_car_wash(cr, rng):
    cr.set_source(vgrad(cr, 0, 1250, [(0, (0.20, 0.45, 0.75)), (1, (0.45, 0.70, 0.90))]))
    cr.paint()
    cr.set_source_rgba(1, 1, 1, 0.12); cr.set_line_width(3)
    for x in range(0, W, 90):
        cr.move_to(x, 0); cr.line_to(x, 1250); cr.stroke()
    for y in range(0, 1250, 90):
        cr.move_to(0, y); cr.line_to(W, y); cr.stroke()
    cr.set_source_rgb(0.95, 0.2, 0.5); rrect(cr, 240, 200, 600, 110, 24); cr.fill()
    cr.select_font_face(UI_FONT); cr.set_font_size(62); cr.set_source_rgb(1, 1, 1)
    e = te(cr, "SUDZ CAR WASH")
    cr.move_to(540 - e.width / 2 - e.x_bearing, 280); cr.show_text("SUDZ CAR WASH")
    cr.set_source(vgrad(cr, 1210, H, [(0, (0.55, 0.60, 0.65)), (1, (0.35, 0.38, 0.42))]))
    cr.rectangle(0, 1210, W, H - 1210); cr.fill()
    cr.set_source_rgba(0.6, 0.85, 1, 0.25)
    for _ in range(10):
        ellipse(cr, rng.uniform(0, W), rng.uniform(1300, H), rng.uniform(60, 160), rng.uniform(10, 25)); cr.fill()


def draw_brushes(cr, t):
    for cx in (40, 1040):
        cr.save()
        rrect(cr, cx - 70, 420, 140, 1150, 40); cr.clip()
        cr.set_source_rgb(0.15, 0.35, 0.85); cr.paint()
        off = (t * 400) % 60
        cr.set_source_rgb(0.95, 0.25, 0.55); cr.set_line_width(22)
        for y in range(380, 1600, 60):
            cr.move_to(cx - 80, y + off); cr.line_to(cx + 80, y + off + 30); cr.stroke()
        cr.restore()


def bg_gas_station(cr, rng):
    cr.set_source(vgrad(cr, 0, 1200, [(0, (0.35, 0.20, 0.45)), (1, (0.95, 0.55, 0.40))]))
    cr.paint()
    # canopy
    cr.set_source_rgb(0.92, 0.92, 0.94); cr.rectangle(0, 330, W, 120); cr.fill()
    cr.set_source_rgb(0.15, 0.55, 0.35); cr.rectangle(0, 420, W, 30); cr.fill()
    cr.set_source_rgba(1, 1, 0.9, 0.9)
    for x in range(80, W, 230):
        rrect(cr, x, 450, 140, 14, 7); cr.fill()
    g = cairo.LinearGradient(0, 460, 0, 1200)
    g.add_color_stop_rgba(0, 1, 1, 0.85, 0.35); g.add_color_stop_rgba(1, 1, 1, 0.85, 0)
    cr.set_source(g); cr.rectangle(0, 460, W, 740); cr.fill()
    # pillars + pumps
    for x in (150, 930):
        cr.set_source_rgb(0.8, 0.8, 0.82); cr.rectangle(x - 25, 450, 50, 760); cr.fill()
        cr.set_source_rgb(0.15, 0.55, 0.35); rrect(cr, x - 70, 900, 140, 310, 18); cr.fill()
        cr.set_source_rgb(0.1, 0.1, 0.12); rrect(cr, x - 45, 930, 90, 70, 8); cr.fill()
        cr.set_source_rgb(0.4, 1, 0.5); cr.select_font_face(UI_FONT); cr.set_font_size(30)
        cr.move_to(x - 38, 978); cr.show_text("$$$")
    # price sign
    cr.set_source_rgb(0.2, 0.2, 0.22); cr.rectangle(520, 120, 40, 210); cr.fill()
    rrect(cr, 380, 40, 320, 150, 18); cr.set_source_rgb(0.1, 0.1, 0.12); cr.fill()
    cr.set_source_rgb(1, 0.8, 0.2); cr.set_font_size(78)
    e = te(cr, "$4.89")
    cr.move_to(540 - e.width / 2 - e.x_bearing, 145); cr.show_text("$4.89")
    cr.set_source(vgrad(cr, 1200, H, [(0, (0.45, 0.45, 0.47)), (1, (0.25, 0.25, 0.27))]))
    cr.rectangle(0, 1200, W, H - 1200); cr.fill()
    cr.set_source_rgba(0.1, 0.1, 0.1, 0.3)
    for _ in range(5):
        ellipse(cr, rng.uniform(80, 1000), rng.uniform(1300, 1850), rng.uniform(40, 90), rng.uniform(10, 22)); cr.fill()


def draw_speedbump(cr):
    y0 = 1690
    cr.save()
    cr.move_to(-20, y0 + 70)
    cr.curve_to(200, y0 - 10, 880, y0 - 10, 1100, y0 + 70)
    cr.close_path()
    cr.clip_preserve()
    cr.set_source_rgb(0.98, 0.80, 0.1); cr.fill()
    cr.set_source_rgb(0.1, 0.1, 0.1)
    for x in range(-100, 1200, 140):
        cr.move_to(x, y0 + 80); cr.line_to(x + 60, y0 - 20); cr.line_to(x + 120, y0 - 20); cr.line_to(x + 60, y0 + 80); cr.close_path(); cr.fill()
    cr.restore()


BACKGROUNDS = {"gas_station": bg_gas_station, "parking_lot": bg_parking_lot, "snow_lot": bg_snow_lot, "garage": bg_garage,
               "street": bg_street, "car_wash": bg_car_wash}


# ============================================================ the car
def draw_car(cr, c, x, ground, size, st):
    """c = cast spec, st = per-frame state dict."""
    col = c["color"]
    dark = shade(col, 0.72)
    ex = c["extras"]
    cr.save()
    cr.translate(x + st["dx"], ground)
    cr.scale(size, size)
    # shadow
    k = max(0.4, 1 - st["hop"] * 4)
    for i, (rx, ry, a) in enumerate([(0.74, 0.085, 0.06), (0.66, 0.07, 0.08), (0.60, 0.055, 0.12), (0.54, 0.04, 0.18)]):
        cr.set_source_rgba(0, 0, 0, a * k)
        ellipse(cr, 0.05, 0.004, rx * (1 - st["hop"] * 0.3), ry); cr.fill()
    cr.translate(0, -st["hop"])
    sq = st["squash"]
    cr.scale(1 - sq * 0.5, 1 + sq)
    lw = 0.014
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    bw = 1.0
    lift, bh = c["lift"], c["body_h"]
    btop = -(lift + bh)
    # wheels
    for sx in (-1, 1):
        wx = sx * (bw / 2 - c["wheel_w"] / 2 - 0.03)
        ww, wh = c["wheel_w"], c["wheel_h"] + 0.02
        rrect(cr, wx - ww / 2, -wh, ww, wh, 0.045)
        g = cairo.LinearGradient(wx - ww / 2, 0, wx + ww / 2, 0)
        g.add_color_stop_rgb(0, 0.03, 0.03, 0.035); g.add_color_stop_rgb(0.35, 0.20, 0.20, 0.22)
        g.add_color_stop_rgb(0.55, 0.13, 0.13, 0.14); g.add_color_stop_rgb(1, 0.02, 0.02, 0.02)
        cr.set_source(g); cr.fill()
        cr.save(); rrect(cr, wx - ww / 2, -wh, ww, wh, 0.045); cr.clip()
        cr.set_source_rgba(0, 0, 0, 0.55); cr.set_line_width(0.014)
        for k in range(6):
            yy = -wh + 0.02 + k * (wh - 0.02) / 5.5
            cr.move_to(wx - ww / 2, yy); cr.line_to(wx + ww / 2, yy + 0.012); cr.stroke()
        cr.restore()
        if "donut" in ex and sx == 1:  # skinny temporary spare on the front wheel, bright yellow stripe
            cr.set_source_rgb(0.75, 0.76, 0.78); rrect(cr, wx - ww * 0.28, -wh * 0.78, ww * 0.56, wh * 0.30, 0.02); cr.fill()
            cr.set_source_rgb(1.0, 0.82, 0.1); cr.rectangle(wx - ww * 0.30, -wh * 0.50, ww * 0.60, wh * 0.10); cr.fill()
    if lift > 0.15:  # lifted suspension bits
        cr.set_source_rgb(0.9, 0.25, 0.15)
        for sx in (-1, 1):
            cr.rectangle(sx * 0.22 - 0.03, btop + bh, 0.06, lift - 0.02); cr.fill()
        cr.set_source_rgb(0.2, 0.2, 0.2); cr.rectangle(-0.35, -lift * 0.55, 0.7, 0.035); cr.fill()
    if "spoiler" in ex:
        cr.set_source_rgb(0.1, 0.1, 0.1)
        for sx in (-1, 1):
            cr.rectangle(sx * 0.30 - 0.015, btop - c["cabin_h"] * 0.9, 0.03, c["cabin_h"] * 0.7); cr.fill()
        rrect(cr, -0.52, btop - c["cabin_h"] * 0.98, 1.04, 0.06, 0.02); cr.fill()
    # cabin
    cwb, cwt, ch = c["cabin_wb"], c["cabin_wt"], c["cabin_h"]
    cr.move_to(-cwb / 2, btop + 0.02)
    cr.curve_to(-cwb / 2 + 0.02, btop - ch * 0.5, -cwt / 2 - 0.03, btop - ch, -cwt / 2 + 0.05, btop - ch)
    cr.line_to(cwt / 2 - 0.05, btop - ch)
    cr.curve_to(cwt / 2 + 0.03, btop - ch, cwb / 2 - 0.02, btop - ch * 0.5, cwb / 2, btop + 0.02)
    cr.close_path()
    cr.set_source_rgb(*shade(col, 1.05)); cr.fill_preserve()
    volume(cr, -cwb / 2, cwb / 2, btop - ch, btop + 0.02, 0.9)
    cr.set_source_rgb(*shade(col, 0.45)); cr.set_line_width(lw); cr.stroke()
    # glass
    gi = 0.05
    gwb, gwt = cwb - gi * 2.2, cwt - gi * 1.6
    gtop, gbot = btop - ch + gi, btop - 0.012
    cr.move_to(-gwb / 2, gbot)
    cr.curve_to(-gwb / 2 + 0.02, (gtop + gbot) / 2, -gwt / 2 - 0.02, gtop, -gwt / 2 + 0.04, gtop)
    cr.line_to(gwt / 2 - 0.04, gtop)
    cr.curve_to(gwt / 2 + 0.02, gtop, gwb / 2 - 0.02, (gtop + gbot) / 2, gwb / 2, gbot)
    cr.close_path()
    cr.save()
    cr.clip_preserve()
    dim = 0.55 if st["emo"] == "dead" else 1.0
    cr.set_source(vgrad(cr, gtop, gbot, [(0, (0.55 * dim, 0.80 * dim, 0.95 * dim)), (1, (0.22 * dim, 0.42 * dim, 0.62 * dim))]))
    cr.fill()
    g = cairo.RadialGradient(-0.12, gtop, 0.02, -0.12, gtop, gwb * 0.7)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.45 * dim); g.add_color_stop_rgba(1, 1, 1, 1, 0)
    cr.set_source(g); cr.paint()
    cr.set_source_rgba(1, 1, 1, 0.42)
    cr.move_to(-0.20, gbot); cr.curve_to(-0.16, gtop + 0.05, -0.08, gtop, -0.04, gtop)
    cr.line_to(0.04, gtop); cr.curve_to(-0.02, gtop + 0.02, -0.08, gbot - 0.05, -0.10, gbot); cr.close_path(); cr.fill()
    cr.set_source_rgba(1, 1, 1, 0.25)
    cr.move_to(0.0, gbot); cr.line_to(0.09, gtop); cr.line_to(0.12, gtop); cr.line_to(0.03, gbot); cr.close_path(); cr.fill()
    g = cairo.LinearGradient(0, gtop, 0, gbot)
    g.add_color_stop_rgba(0.6, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, 0.35)
    cr.set_source(g); cr.paint()
    if "tint" in ex:  # limo-dark window tint
        cr.set_source_rgba(0.02, 0.02, 0.05, 0.62); cr.paint()
    if "babysign" in ex:
        cr.save(); cr.translate(gwb / 2 - 0.12, gbot - 0.09); cr.rotate(math.pi / 4)
        cr.set_source_rgb(1, 0.85, 0.1); cr.rectangle(-0.045, -0.045, 0.09, 0.09); cr.fill()
        cr.restore()
    cr.restore()
    # mirrors
    for sx in (-1, 1):
        cr.set_source_rgb(*dark); ellipse(cr, sx * (cwb / 2 + 0.03), btop - 0.04, 0.05, 0.035); cr.fill()
    # roof stuff
    rt = btop - ch
    if "roofbar" in ex:
        cr.set_source_rgb(0.1, 0.1, 0.1); rrect(cr, -cwt / 2, rt - 0.05, cwt, 0.05, 0.02); cr.fill()
        for k in range(4):
            cr.set_source_rgb(1, 0.95, 0.7); ellipse(cr, -cwt / 2 + 0.09 + k * (cwt - 0.18) / 3, rt - 0.025, 0.03, 0.018); cr.fill()
    if "roofrack" in ex:
        cr.set_source_rgb(0.15, 0.15, 0.15)
        cr.rectangle(-cwt / 2 + 0.02, rt - 0.03, cwt - 0.04, 0.02); cr.fill()
        cr.set_source_rgb(0.2, 0.25, 0.3); rrect(cr, -cwt / 2 + 0.06, rt - 0.11, cwt - 0.12, 0.08, 0.04); cr.fill()
    # body
    rrect(cr, -bw / 2, btop, bw, bh, 0.09)
    cr.set_source(vgrad(cr, btop, btop + bh, [(0, shade(col, 1.12)), (0.5, col), (1, shade(col, 0.80))]))
    cr.fill_preserve()
    volume(cr, -bw / 2, bw / 2, btop, btop + bh, 1.0)
    cr.set_source_rgb(*shade(col, 0.45)); cr.set_line_width(lw); cr.stroke()
    # specular streak along the top of the hood
    g = cairo.LinearGradient(-bw / 2, 0, bw / 2, 0)
    g.add_color_stop_rgba(0, 1, 1, 1, 0); g.add_color_stop_rgba(0.3, 1, 1, 1, 0.55)
    g.add_color_stop_rgba(0.6, 1, 1, 1, 0.15); g.add_color_stop_rgba(1, 1, 1, 1, 0)
    cr.set_source(g); rrect(cr, -bw / 2 + 0.08, btop + 0.018, bw - 0.16, 0.022, 0.011); cr.fill()
    if "stripes" in ex:
        cr.set_source_rgb(0.1, 0.1, 0.1)
        for sx in (-1, 1):
            cr.rectangle(sx * 0.06 - 0.03, btop + 0.005, 0.06, bh - 0.01); cr.fill()
    # bumper
    rrect(cr, -bw / 2 + 0.01, btop + bh * 0.78, bw - 0.02, bh * 0.24, 0.05)
    bc = shade(col, 0.6) if "bullbar" not in ex else (0.12, 0.12, 0.12)
    cr.set_source(vgrad(cr, btop + bh * 0.78, btop + bh * 1.02, [(0, shade(bc, 1.35)), (0.25, bc), (1, shade(bc, 0.55))])); cr.fill()
    if "splitter" in ex:
        cr.set_source_rgb(0.08, 0.08, 0.08); rrect(cr, -0.52, btop + bh - 0.01, 1.04, 0.035, 0.015); cr.fill()
    if "bullbar" in ex:
        cr.set_source_rgb(0.2, 0.2, 0.2); cr.set_line_width(0.03)
        rrect(cr, -0.36, btop + bh * 0.45, 0.72, bh * 0.62, 0.06); cr.stroke()
    if "rust" in ex:
        cr.set_source_rgba(0.55, 0.28, 0.12, 0.85)
        for (rx, ry, rr) in [(-0.40, 0.70, 0.035), (-0.36, 0.78, 0.02), (0.42, 0.55, 0.03), (0.33, 0.85, 0.025)]:
            ellipse(cr, rx, btop + bh * ry, rr * 1.4, rr); cr.fill()
    if "dent" in ex:
        cr.set_source_rgba(0, 0, 0, 0.18); ellipse(cr, 0.30, btop + bh * 0.25, 0.06, 0.025); cr.fill()
    # plate
    cr.set_source_rgb(0.97, 0.97, 0.93)
    pw, ph = 0.22, 0.07
    rrect(cr, -pw / 2, btop + bh * 0.80, pw, ph, 0.012); cr.fill()
    cr.set_source_rgb(0.1, 0.15, 0.4)
    cr.select_font_face(UI_FONT); cr.set_font_size(0.042)
    e = te(cr, c["plate"])
    s = min(1, (pw - 0.03) / max(e.width, 1e-3))
    cr.save(); cr.translate(0, btop + bh * 0.80 + ph * 0.72); cr.scale(s, 1)
    cr.move_to(-e.width / 2 - e.x_bearing, 0); cr.show_text(c["plate"]); cr.restore()
    if "platecover" in ex:  # smoked plastic plate cover
        cr.set_source_rgba(0.06, 0.07, 0.09, 0.93)
        rrect(cr, -pw / 2 - 0.008, btop + bh * 0.80 - 0.008, pw + 0.016, ph + 0.016, 0.016); cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.22)
        rrect(cr, -pw / 2, btop + bh * 0.80 - 0.002, pw * 0.55, ph * 0.28, 0.01); cr.fill()
    # ------- face
    ba, braise, lidt, lidb, pscale, mbase, _ = EMO.get(st["emo"], EMO["neutral"])
    lidt = max(lidt, st["blink"])
    erx, ery = c["eye_rx"], c["eye_ry"]
    ey = btop + bh * 0.34
    exs = 0.30
    if "lightbar" in ex:
        cr.set_source_rgba(0.3, 0.85, 1, 0.9 if st["emo"] != "dead" else 0.15)
        rrect(cr, -0.42, ey - 0.008, 0.84, 0.016, 0.008); cr.fill()
    for sx in (-1, 1):
        cx = sx * exs
        # housing
        cr.set_source_rgb(*shade(col, 0.5)); ellipse(cr, cx, ey, erx + 0.018, ery + 0.018); cr.fill()
        cr.save()
        ellipse(cr, cx, ey, erx, ery); cr.clip()
        if st["emo"] == "dead":
            cr.set_source_rgb(0.35, 0.37, 0.40); cr.paint()
        else:
            g = cairo.RadialGradient(cx - erx * 0.25, ey - ery * 0.3, 0.005, cx, ey, erx * 1.1)
            g.add_color_stop_rgb(0, 1, 1, 1); g.add_color_stop_rgb(0.6, 0.95, 0.95, 0.93); g.add_color_stop_rgb(1, 0.72, 0.72, 0.74)
            cr.set_source(g); cr.paint()
            pr = ery * 0.62 * pscale
            px = cx + st["look"] * erx * 0.38 + st["jit"] * 0.01
            py = ey + (0.012 if st["emo"] == "sad" else 0)
            g = cairo.RadialGradient(px - pr * 0.3, py - pr * 0.3, pr * 0.1, px, py, pr)
            g.add_color_stop_rgb(0, 0.28, 0.26, 0.30); g.add_color_stop_rgb(1, 0.03, 0.03, 0.05)
            cr.set_source(g); ellipse(cr, px, py, pr, pr); cr.fill()
            cr.set_source_rgba(1, 1, 1, 0.95); ellipse(cr, px - pr * 0.38, py - pr * 0.38, pr * 0.32, pr * 0.32); cr.fill()
            cr.set_source_rgba(1, 1, 1, 0.6); ellipse(cr, px + pr * 0.35, py + pr * 0.35, pr * 0.13, pr * 0.13); cr.fill()
            if "lightbar" in ex:  # EV eyes glow a little blue
                cr.set_source_rgba(0.3, 0.8, 1, 0.18); cr.paint()
        # lids
        cr.set_source_rgb(*shade(col, 0.95))
        if lidt > 0:
            lh = (ery * 2 + 0.02) * lidt
            cr.rectangle(cx - erx - 0.01, ey - ery - 0.01, erx * 2 + 0.02, lh); cr.fill()
            if st["emo"] != "dead":
                g = cairo.LinearGradient(0, ey - ery - 0.01 + lh, 0, ey - ery + lh + 0.03)
                g.add_color_stop_rgba(0, 0, 0, 0, 0.25); g.add_color_stop_rgba(1, 0, 0, 0, 0)
                cr.set_source(g); cr.rectangle(cx - erx, ey - ery - 0.01 + lh, erx * 2, 0.04); cr.fill()
            cr.set_source_rgb(*shade(col, 0.95))
        if lidb > 0:
            hb = (ery * 2) * lidb
            cr.rectangle(cx - erx - 0.01, ey + ery - hb, erx * 2 + 0.02, hb + 0.01); cr.fill()
        cr.restore()
        cr.set_source_rgb(*shade(col, 0.35)); cr.set_line_width(0.012)
        ellipse(cr, cx, ey, erx, ery); cr.stroke()
        # brow
        by = ey - ery - 0.035 - braise - st["browpop"]
        inner, outer = cx - sx * erx * 0.9, cx + sx * erx * 0.9
        cr.set_source_rgb(0.1, 0.1, 0.1) if sum(col) > 1.2 else cr.set_source_rgb(0.85, 0.85, 0.85)
        cr.set_line_width(0.028); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(outer, by); cr.line_to(inner, by + ba * 0.08); cr.stroke()
    # mouth / grille
    mo = max(st["mouth"], mbase)
    mw = c["mouth_w"] * (1.12 if st["emo"] in ("happy", "proud") else 0.9 if st["emo"] == "sad" else 1.0)
    if st["emo"] == "shocked" and st["mouth"] < 0.2:
        mw *= 0.55
    my = btop + bh * 0.64
    mh = 0.04 + mo * 0.13
    rrect(cr, -mw / 2, my - mh / 2, mw, mh, min(0.03, mh / 2))
    cr.set_source(vgrad(cr, my - mh / 2, my + mh / 2, [(0, (0.02, 0.02, 0.02)), (1, (0.16, 0.14, 0.15))])); cr.fill_preserve()
    cr.save(); cr.clip()
    if mo > 0.15:
        cr.set_source_rgb(0.85, 0.25, 0.3); ellipse(cr, 0, my + mh / 2, mw * 0.3, mh * 0.45); cr.fill()
        cr.set_source_rgb(0.95, 0.95, 0.95); cr.rectangle(-mw / 2, my - mh / 2, mw, 0.018); cr.fill()
    else:
        if "lightbar" not in ex:
            cr.set_source_rgba(1, 1, 1, 0.18); cr.set_line_width(0.008)
            for k in range(1, 4):
                xx = -mw / 2 + k * mw / 4
                cr.move_to(xx, my - mh); cr.line_to(xx, my + mh); cr.stroke()
    cr.restore()
    cr.set_source_rgb(*shade(col, 0.35)); cr.set_line_width(0.01)
    rrect(cr, -mw / 2, my - mh / 2, mw, mh, min(0.03, mh / 2)); cr.stroke()
    # ------- per-episode accessories ("wear" in the episode file)
    rt = btop - ch
    if "snowcap" in ex:
        cr.set_source_rgb(0.97, 0.98, 1.0)
        cr.move_to(-cwt / 2 - 0.02, rt + 0.015)
        cr.curve_to(-cwt / 2, rt - 0.07, -0.05, rt - 0.09, 0.02, rt - 0.075)
        cr.curve_to(0.12, rt - 0.10, cwt / 2 + 0.02, rt - 0.06, cwt / 2 + 0.02, rt + 0.015)
        cr.close_path(); cr.fill_preserve()
        cr.set_source_rgba(0.6, 0.7, 0.85, 0.6); cr.set_line_width(0.008); cr.stroke()
    if "snowpile" in ex:
        cr.move_to(-0.62, 0.005)
        cr.curve_to(-0.55, -0.14, -0.30, -0.17, -0.10, -0.15)
        cr.curve_to(0.10, -0.19, 0.40, -0.15, 0.62, 0.005)
        cr.close_path()
        cr.set_source(vgrad(cr, -0.19, 0.0, [(0, (1, 1, 1)), (1, (0.80, 0.86, 0.95))])); cr.fill_preserve()
        cr.set_source_rgba(0.55, 0.65, 0.80, 0.7); cr.set_line_width(0.01); cr.stroke()
    if "bow" in ex:
        red, dred = (0.86, 0.08, 0.12), (0.55, 0.03, 0.06)
        cr.set_source(vgrad(cr, rt, btop, [(0, red), (1, dred)]))
        cr.rectangle(-0.035, rt, 0.07, btop - rt + 0.01); cr.fill()
        by = rt - 0.01
        for sx in (-1, 1):  # loops
            cr.move_to(0, by)
            cr.curve_to(sx * 0.10, by - 0.20, sx * 0.26, by - 0.12, sx * 0.20, by - 0.02)
            cr.curve_to(sx * 0.16, by + 0.03, sx * 0.06, by + 0.01, 0, by)
            cr.set_source(vgrad(cr, by - 0.18, by + 0.03, [(0, shade(red, 1.25)), (1, dred)])); cr.fill_preserve()
            cr.set_source_rgb(*shade(dred, 0.7)); cr.set_line_width(0.01); cr.stroke()
            cr.move_to(sx * 0.02, by + 0.01)  # tails
            cr.line_to(sx * 0.13, by + 0.10); cr.line_to(sx * 0.09, by + 0.12); cr.line_to(sx * 0.0, by + 0.03)
            cr.close_path(); cr.set_source_rgb(*red); cr.fill()
        cr.set_source_rgb(*shade(red, 0.9)); ellipse(cr, 0, by - 0.005, 0.045, 0.035); cr.fill()
        cr.set_source_rgba(1, 1, 1, 0.45); ellipse(cr, -0.012, by - 0.018, 0.015, 0.01); cr.fill()
    cr.restore()


# ============================================================ text
def outlined_text(cr, txt, x, y, size, fill, stroke=(0, 0, 0), sw=0.16, font=CAP_FONT):
    cr.select_font_face(font)
    cr.set_font_size(size)
    cr.move_to(x, y)
    cr.text_path(txt)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_source_rgb(*stroke); cr.set_line_width(size * sw); cr.stroke_preserve()
    cr.set_source_rgb(*fill); cr.fill()


def chunk_words(text):
    words = text.split()
    chunks, cur = [], []
    for w in words:
        trial = " ".join(cur + [w])
        if cur and (len(cur) >= 3 or len(trial) > 15):
            chunks.append(cur); cur = [w]
        else:
            cur.append(w)
        if w[-1] in ".?!," and len(cur) >= 1 and len(" ".join(cur)) > 6:
            chunks.append(cur); cur = []
    if cur:
        chunks.append(cur)
    return chunks


def word_timing(text, start, dur):
    words = text.split()
    wts = np.array([len(w.strip(".,!?\"'")) + 2.5 + (4 if w[-1] in ".?!," else 0) for w in words], float)
    edges = np.concatenate([[0], np.cumsum(wts)]) / wts.sum() * dur + start
    return [(words[i], edges[i], edges[i + 1]) for i in range(len(words))]


def draw_caption(cr, line, t):
    timing = line["timing"]
    chunks = chunk_words(line["text"])
    idx = 0
    for ci, ch in enumerate(chunks):
        n = len(ch)
        ws = timing[idx:idx + n]
        if t < ws[-1][2] or ci == len(chunks) - 1:
            break
        idx += n
    ws = timing[idx:idx + n]
    cstart = ws[0][1]
    pop = 1 + 0.35 * max(0, 1 - (t - cstart) / 0.09)
    size = 104
    cr.select_font_face(CAP_FONT); cr.set_font_size(size)
    space = te(cr, "a a").x_advance - te(cr, "aa").x_advance
    disp = [w.upper() for w, _, _ in ws]
    widths = [te(cr, d).x_advance for d in disp]
    total = sum(widths) + space * (len(disp) - 1)
    scale = min(min(1.0, 960 / total) * pop, 1040 / total)  # pop never pushes text off-frame
    cr.save()
    cr.translate(W / 2, CAP_Y)
    cr.scale(scale, scale)
    x = -total / 2
    for (w, a, b), d, wd in zip(ws, disp, widths):
        active = a <= t < b + 0.05
        fill = (1, 0.88, 0.2) if active else (1, 1, 1)
        outlined_text(cr, d, x, size * 0.35, size, fill)
        x += wd + space
    cr.restore()
    # speaker tag
    c = CAST[line["who"]]
    cr.select_font_face(UI_FONT); cr.set_font_size(40)
    label = c["name"] + (" - " + c["model"] if c.get("model") else "")
    e = te(cr, label)
    tw = e.width + 50
    rrect(cr, W / 2 - tw / 2, CAP_Y - 150, tw, 62, 31)
    cr.set_source_rgb(*c["tag"]); cr.fill_preserve()
    cr.set_source_rgb(0, 0, 0); cr.set_line_width(5); cr.stroke()
    cr.set_source_rgb(1, 1, 1) if sum(c["tag"]) < 2.2 else cr.set_source_rgb(0.05, 0.05, 0.05)
    cr.move_to(W / 2 - e.width / 2 - e.x_bearing, CAP_Y - 104); cr.show_text(label)


def wrap(cr, text, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if te(cr, trial).x_advance > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = trial
    lines.append(cur)
    return lines


def draw_title(cr, title, t):
    cr.select_font_face(UI_FONT); cr.set_font_size(62)
    lines = wrap(cr, title.upper(), 860)
    lh = 76
    bh = lh * len(lines) + 50
    slide = min(1, t / 0.25)
    y0 = 150 - (1 - slide) * 300
    cr.save()
    cr.translate(W / 2, y0 + bh / 2); cr.rotate(-0.02); cr.translate(-W / 2, -(y0 + bh / 2))
    rrect(cr, 70, y0, W - 140, bh, 28)
    cr.set_source_rgb(1, 1, 1); cr.fill_preserve()
    cr.set_source_rgb(0, 0, 0); cr.set_line_width(8); cr.stroke()
    cr.set_source_rgb(0.05, 0.05, 0.05)
    for i, ln in enumerate(lines):
        e = te(cr, ln)
        cr.move_to(W / 2 - e.width / 2 - e.x_bearing, y0 + 25 + lh * (i + 1) - 18)
        cr.show_text(ln)
    cr.restore()
    cr.select_font_face(UI_FONT); cr.set_font_size(34)
    cr.set_source_rgba(1, 1, 1, 0.75)
    e = te(cr, CHANNEL)
    cr.move_to(W / 2 - e.width / 2, y0 + bh + 60); cr.show_text(CHANNEL)


# ============================================================ build
def build(ep_path, out_path=None, still=None):
    ep = json.load(open(ep_path))
    base = os.path.splitext(os.path.basename(ep_path))[0]
    out_path = out_path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", base + ".mp4")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    cast_ids = ep["cast"]
    rng = np.random.default_rng(zlib.crc32(base.encode()))

    # ---------- audio timeline
    lines, effects = [], []
    cur = 0.2
    for i, ln in enumerate(ep["lines"]):
        if ln.get("sfx_before"):
            s = audio.sfx(ln["sfx_before"], i)
            effects.append((cur, s, ln["sfx_before"]))
            cur += len(s) / audio.SR * ln.get("sfx_overlap", 0.7)
        c = CAST[ln["who"]]
        speech = audio.tts(ln["text"], c["voice"], round(ln.get("speed", c["speed"]) * ENERGY_SPEED, 3),
                           emotion=ln.get("emotion", "neutral"), pitch=c.get("pitch", 0.0))
        dur = len(speech) / audio.SR
        L = dict(ln, start=cur, end=cur + dur, audio=speech, env=audio.envelope(speech, FPS))
        L["timing"] = word_timing(ln["text"], cur + 0.03, dur - 0.08)
        lines.append(L)
        cur += dur
        if ln.get("sfx_after"):
            s = audio.sfx(ln["sfx_after"], i + 100)
            effects.append((cur + 0.05, s, ln["sfx_after"]))
            cur += len(s) / audio.SR * ln.get("sfx_overlap", 0.7)
        cur += ln.get("pause", 0.05)
    total = cur + 0.7
    N = int(total * FPS)
    n = int(total * audio.SR)
    voice = np.zeros(n, np.float32)
    fx = np.zeros(n, np.float32)
    for L in lines:
        i = int(L["start"] * audio.SR); voice[i:i + len(L["audio"])] += L["audio"][:n - i]
    for at, s, _ in effects:
        i = int(at * audio.SR); fx[i:i + len(s)] += s[:n - i]
    def _delay(x, ms, g):
        d = int(audio.SR * ms / 1000)
        y = np.zeros_like(x); y[d:] = x[:-d] * g
        return y
    room = _delay(voice, 19, 0.10) + _delay(voice, 37, 0.07) + _delay(voice, 61, 0.04)
    voice = voice + np.convolve(room, np.ones(6) / 6, mode="same").astype(np.float32)
    mus = audio.music(total, seed=ep.get("music_seed", 7), mood=ep.get("music", "funky"))
    talk = (np.abs(voice) > 0.02).astype(np.float32)
    talk = np.convolve(talk, np.ones(int(0.25 * audio.SR)) / (0.25 * audio.SR), mode="same")
    duck = 0.30 - 0.15 * np.clip(talk * 3, 0, 1)
    mix = voice * 0.95 + fx * 0.8 + mus * duck
    mix = mix / max(1.0, np.max(np.abs(mix)) / 0.97)
    wav = out_path[:-4] + ".wav"
    sf.write(wav, mix, audio.SR)

    # ---------- visuals setup
    bgs = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    BACKGROUNDS[ep["scene"]](cairo.Context(bgs), np.random.default_rng(3))
    # depth of field: soften the background so the cars read as closer
    import cv2
    bgs.flush()
    arr = np.ndarray((H, W, 4), np.uint8, buffer=bgs.get_data())
    small = cv2.resize(arr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 1.6)
    big = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)
    sharp_from = int(GROUND - 260)  # keep the floor near the cars crisp
    blend = np.clip((np.arange(H) - (sharp_from - 200)) / 200.0, 0, 1)[:, None, None]
    arr[:] = (big * (1 - blend) + arr * blend).astype(np.uint8)
    bgs.mark_dirty()
    k = len(cast_ids)
    xs = {1: [540], 2: [282, 798], 3: [185, 540, 895]}[k]
    sizes = {1: 600, 2: 490, 3: 320}[k]
    pos = {cid: xs[i] for i, cid in enumerate(cast_ids)}
    # optional per-episode accessories, e.g. "wear": {"rusty": ["bow"]}  (bow, snowcap, snowpile, platecover)
    # a line can add/remove them mid-episode: "wear_off": {"al": ["platecover"]}, "wear_on": {...}
    specs = {cid: dict(CAST[cid], extras=CAST[cid]["extras"] + ep.get("wear", {}).get(cid, [])) for cid in cast_ids}
    emo = {cid: ep.get("start_emotions", {}).get(cid, "neutral") for cid in cast_ids}
    blink_next = {cid: rng.uniform(1, 4) for cid in cast_ids}
    snow = rng.uniform(0, 1, (140, 3))
    bubbles = rng.uniform(0, 1, (40, 3))
    shakes = [(at, nm) for at, _, nm in effects if nm in ("rev", "start", "scrape", "thud", "screech", "horn")]

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    frames = [int(still * FPS)] if still is not None else range(N)
    proc = None
    if still is None:
        proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                                 "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
                                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                                 "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart",
                                 out_path], stdin=subprocess.PIPE)
    # emotion state must be replayed from t=0 for stills
    applied = set()
    for f in (range(frames[0] + 1) if still is not None else frames):
        t = f / FPS
        active = None
        for li, L in enumerate(lines):
            if L["start"] <= t:
                if li not in applied:
                    applied.add(li)
                    emo[L["who"]] = L.get("emotion", "neutral")
                    for who, e in L.get("react", {}).items():
                        emo[who] = e
                    for who, items in L.get("wear_off", {}).items():
                        if who in specs:
                            specs[who]["extras"] = [x for x in specs[who]["extras"] if x not in items]
                    for who, items in L.get("wear_on", {}).items():
                        if who in specs:
                            specs[who]["extras"] = specs[who]["extras"] + list(items)
            if L["start"] <= t < L["end"] + 0.12:
                active = L
        if still is not None and f != frames[0]:
            continue
        # slow camera drift: background moves less than the cars (parallax)
        cam_x = math.sin(t * 0.45) * (14 if k < 3 else 7)
        cr.save()
        cr.translate(W / 2, H / 2); cr.scale(1.04, 1.04); cr.translate(-W / 2 + cam_x * 0.35, -H / 2)
        cr.set_source_surface(bgs); cr.paint()
        cr.restore()
        if ep["scene"] == "car_wash":
            draw_brushes(cr, t)
        sx = sy = 0
        for at, nm in shakes:
            if at <= t < at + 0.5:
                a = (1 - (t - at) / 0.5) * 12
                sx += math.sin(t * 90) * a; sy += math.cos(t * 77) * a
        zoom = 1.0
        if active:
            dt = t - active["start"]
            big = active.get("emotion") in ("shocked", "panic", "angry")
            target = (1.10 if big else 1.045) if k < 3 else (1.05 if big else 1.02)
            zoom = 1 + (target - 1) * min(1, dt / 0.12) if dt < 0.12 else target - (target - 1) * min(1, (dt - 0.12) / 1.5) * 0.6
        cr.save(); cr.translate(sx + cam_x, sy)
        cr.translate(W / 2, GROUND - 250); cr.scale(zoom, zoom); cr.translate(-W / 2, -(GROUND - 250))
        speaker = active["who"] if active else None
        for cid in cast_ids:
            c = specs[cid]
            if t > blink_next[cid] + 0.13:
                blink_next[cid] = t + rng.uniform(2, 5)
            blink = 1.0 if blink_next[cid] <= t <= blink_next[cid] + 0.12 else 0.0
            mouth = 0.0
            if active and active["who"] == cid:
                fi = int((t - active["start"]) * FPS)
                if 0 <= fi < len(active["env"]):
                    mouth = float(active["env"][fi])
            e = emo[cid]
            shake = EMO.get(e, EMO["neutral"])[6]
            talking = speaker == cid
            ph = zlib.crc32(cid.encode()) % 7
            hop = (0.02 * abs(math.sin(t * 3.4 + ph))) + (mouth * 0.11 if talking else 0)
            if active and active["who"] == cid and t - active["start"] < 0.22:
                hop += 0.06 * math.sin((t - active["start"]) / 0.22 * math.pi)
            if active and active["who"] == cid and e in ("shocked", "panic") and t - active["start"] < 0.3:
                hop += 0.16 * math.sin((t - active["start"]) / 0.3 * math.pi)
            dx = (math.sin(t * 55) * 4 * shake) if (talking or e == "panic") else 0
            if speaker and speaker != cid and speaker in pos:
                look = 1 if pos[speaker] > pos[cid] else -1
            elif speaker and speaker not in pos:
                look = 0
            else:
                others = [pos[o] for o in cast_ids if o != cid]
                look = (1 if others and np.mean(others) > pos[cid] else -1) if others else 0
            st = dict(dx=dx, hop=hop, squash=mouth * 0.07 if talking else 0, emo=e, blink=blink,
                      look=look, mouth=mouth if e != "dead" else 0, jit=math.sin(t * 40) if e == "panic" else 0,
                      browpop=mouth * 0.015 if talking else 0)
            draw_car(cr, c, pos[cid], GROUND, sizes * (1.0 if talking else 0.97), st)
        if "speedbump" in ep.get("props", []):
            draw_speedbump(cr)
        cr.restore()
        if ep["scene"] == "snow_lot":
            cr.set_source_rgba(1, 1, 1, 0.85)
            for (a, b, s) in snow:
                y = (b * H + t * (80 + s * 120)) % H
                x = (a * W + math.sin(t + s * 6) * 30) % W
                ellipse(cr, x, y, 3 + s * 5, 3 + s * 5); cr.fill()
        if ep["scene"] == "car_wash":
            for (a, b, s) in bubbles:
                y = H - ((b * H + t * (60 + s * 80)) % H)
                x = a * W + math.sin(t * 2 + s * 9) * 25
                cr.set_source_rgba(1, 1, 1, 0.5); cr.set_line_width(3)
                ellipse(cr, x, y, 10 + s * 22, 10 + s * 22); cr.stroke()
        # vignette
        g = cairo.RadialGradient(W / 2, H * 0.55, H * 0.35, W / 2, H * 0.55, H * 0.75)
        g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, 0.35)
        cr.set_source(g); cr.paint()
        draw_title(cr, ep["title"], t)
        if active:
            draw_caption(cr, active, t)
        if still is not None:
            png = out_path[:-4] + f"_still_{still:.1f}.png"
            surf.write_to_png(png)
            print(png)
        else:
            surf.flush()
            proc.stdin.write(bytes(surf.get_data()))
    if proc:
        proc.stdin.close(); proc.wait()
        os.remove(wav)
        print(out_path, f"{total:.1f}s")
    return out_path


if __name__ == "__main__":
    args = sys.argv[1:]
    still = None
    if "--still" in args:
        i = args.index("--still"); still = float(args[i + 1]); del args[i:i + 2]
    build(args[0], args[1] if len(args) > 1 else None, still)
