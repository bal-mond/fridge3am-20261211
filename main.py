#!/usr/bin/env python3
"""The Fridge at 3 A.M. - one PNG, stdlib only, deterministic.

Scene: inside a dark fridge, a big cake throws itself a secret birthday
party at 3 a.m. (three lit candles, a wall clock at 3:00) while a milk
carton and a cheese wedge dance beside it under the fridge light.
Rendered at 2x and box-downsampled to 1024x1024 for clean edges.
"""
import math
import os
import struct
import zlib

W = 1024
SS = 2
RW = W * SS
buf = bytearray(RW * RW * 3)

NAVY = (16, 22, 52)
INK = (24, 28, 58)


def _span(y, x0, x1, col, alpha=255):
    if y < 0 or y >= RW:
        return
    x0 = max(0, int(round(x0)))
    x1 = min(RW - 1, int(round(x1)))
    if x1 < x0:
        return
    i = (y * RW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        buf[i:i + n * 3] = bytes(col) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = col
        for k in range(i, i + n * 3, 3):
            buf[k] = int(buf[k] * ia + r * a)
            buf[k + 1] = int(buf[k + 1] * ia + g * a)
            buf[k + 2] = int(buf[k + 2] * ia + b * a)


def rect(x, y, w, h, col, alpha=255):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x * SS, (x + w) * SS - 1, col, alpha)


def rrect(x, y, w, h, r, col, alpha=255):
    for yy in range(int(y * SS), int((y + h) * SS)):
        cy = yy / SS
        dy = min(cy - y, y + h - cy)
        inset = 0.0
        if dy < r:
            inset = r - math.sqrt(max(0.0, r * r - (r - dy) ** 2))
        _span(yy, (x + inset) * SS, (x + w - inset) * SS - 1, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, (cx - dx) * SS, (cx + dx) * SS - 1, col, alpha)


def circle(cx, cy, r, col, alpha=255):
    ellipse(cx, cy, r, r, col, alpha)


def poly(pts, col, alpha=255):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        cy = yy / SS
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= cy < y2) or (y2 <= cy < y1):
                xs.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i] * SS, xs[i + 1] * SS - 1, col, alpha)


def line(x1, y1, x2, y2, width, col, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist * 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, col, alpha)


def polyline(pts, width, col, alpha=255, close=False):
    seq = list(pts) + ([pts[0]] if close else [])
    for i in range(len(seq) - 1):
        line(seq[i][0], seq[i][1], seq[i + 1][0], seq[i + 1][1], width, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, col, alpha=255):
    pts = []
    steps = 40
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, col, alpha)


def gradient(x, y, w, h, top, bottom):
    for yy in range(int(y * SS), int((y + h) * SS)):
        t = (yy / SS - y) / h
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        _span(yy, x * SS, (x + w) * SS - 1, col)


def eye(cx, cy, r, look_x=0, look_y=0):
    circle(cx, cy, r, (255, 255, 255))
    circle(cx + look_x, cy + look_y, r * 0.52, INK)
    circle(cx + look_x - r * 0.18, cy + look_y - r * 0.2, r * 0.17, (255, 255, 255))


def party_hat(cx, cy, w, h, col, stripe, tilt=0):
    tip = (cx + tilt, cy - h)
    poly([(cx - w / 2, cy), (cx + w / 2, cy), tip], col)
    polyline([(cx - w / 2, cy), (cx + w / 2, cy), tip], 7, INK, close=True)
    for t in (0.35, 0.62):
        y = cy - h * t
        half = w / 2 * (1 - t)
        mid = cx + tilt * t
        line(mid - half, y, mid + half, y, 9, stripe)
    circle(tip[0], tip[1], 15, (255, 214, 64))
    circle(tip[0], tip[1], 15, INK, alpha=0)  # keep pompom bright


def write_png(path):
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        row0 = (2 * y) * RW * 3
        row1 = (2 * y + 1) * RW * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for c in range(3):
                raw.append((buf[i0 + c] + buf[i0 + 3 + c] +
                            buf[i1 + c] + buf[i1 + 3 + c]) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def draw():
    # ---- dark kitchen night around the open fridge ----
    gradient(0, 0, W, W, (7, 9, 32), (26, 30, 68))
    for i in range(26):  # deterministic stars in the margins
        sx = (i * 173 + 41) % 1024
        sy = (i * 97 + 23) % 1024
        if sx < 70 or sx > 954 or sy < 40 or sy > 984:
            circle(sx, sy, 3, (255, 240, 180))

    # ---- fridge body and icy cavity ----
    rrect(78, 48, 868, 928, 44, (34, 88, 108))
    rrect(92, 62, 840, 900, 38, (96, 168, 188))
    rrect(118, 88, 788, 848, 30, INK)
    rrect(130, 100, 764, 824, 24, (168, 218, 234))
    ellipse(512, 500, 430, 430, (255, 246, 200), alpha=78)   # fridge glow
    ellipse(150, 920, 260, 150, (30, 50, 110), alpha=60)     # cold corners
    ellipse(880, 920, 260, 150, (30, 50, 110), alpha=60)
    rrect(912, 300, 16, 230, 8, (220, 235, 240))             # door handle

    # ---- bulb + light cone onto the party ----
    line(252, 100, 252, 138, 7, INK)
    circle(252, 162, 52, (255, 220, 110), alpha=80)
    circle(252, 162, 30, (255, 236, 160))
    polyline([(252, 138), (252, 186)], 5, (220, 160, 60))
    poly([(232, 180), (276, 180), (780, 850), (270, 850)],
         (255, 226, 130), alpha=62)

    # ---- wall clock: exactly 3:00 ----
    circle(792, 208, 68, INK)
    circle(792, 208, 59, (255, 252, 240))
    for dx, dy in ((0, -46), (46, 0), (0, 46), (-46, 0)):
        circle(792 + dx, 208 + dy, 6, INK)
    line(792, 208, 792, 164, 9, INK)          # minute hand up
    line(792, 208, 830, 208, 12, INK)         # hour hand on 3
    circle(792, 208, 9, (232, 62, 84))

    # ---- top shelf: sleepy jars who are NOT invited ----
    rrect(146, 350, 732, 30, 10, INK)
    rrect(152, 354, 720, 20, 8, (240, 250, 252))
    # jam jar
    rrect(176, 238, 104, 116, 18, INK)
    rrect(184, 246, 88, 100, 14, (226, 62, 92))
    rrect(180, 222, 96, 30, 8, (255, 196, 64))
    arc(212, 292, 13, 9, 15, 165, 6, (255, 255, 255))
    arc(248, 292, 13, 9, 15, 165, 6, (255, 255, 255))
    # pickle jar
    rrect(372, 226, 112, 128, 18, INK)
    rrect(380, 234, 96, 112, 14, (168, 216, 150))
    rrect(376, 210, 104, 30, 8, (64, 140, 84))
    ellipse(412, 292, 17, 34, (74, 160, 74))
    ellipse(450, 292, 17, 34, (74, 160, 74))
    arc(412, 288, 9, 7, 15, 165, 5, INK)
    arc(450, 288, 9, 7, 15, 165, 5, INK)
    # soda can with a bent straw, dozing
    rrect(556, 244, 84, 110, 14, INK)
    rrect(563, 251, 70, 96, 10, (64, 140, 230))
    rect(563, 286, 70, 26, (255, 255, 255))
    polyline([(598, 246), (598, 208), (632, 192)], 11, (232, 62, 84))
    arc(584, 300, 10, 7, 15, 165, 5, INK)
    arc(614, 300, 10, 7, 15, 165, 5, INK)
    # floating Zzz over the sleepers (shapes, no words)
    for zx, zy, s in ((306, 206, 15), (340, 172, 20), (512, 196, 15)):
        polyline([(zx - s, zy - s), (zx + s, zy - s),
                  (zx - s, zy + s), (zx + s, zy + s)], 7, (70, 90, 170))

    # ---- party bunting strung under the shelf ----
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((158 + 708 * t, 398 + 52 * math.sin(math.pi * t)))
    polyline(pts, 6, INK)
    flag_cols = [(232, 62, 84), (255, 196, 64), (64, 190, 170),
                 (120, 100, 230), (244, 114, 160)]
    for i in range(9):
        t = (i + 0.5) / 9
        fx = 158 + 708 * t
        fy = 398 + 52 * math.sin(math.pi * t)
        poly([(fx - 30, fy), (fx + 30, fy), (fx, fy + 56)], flag_cols[i % 5])

    # ---- stage shelf + crisper drawer with peeking eyes ----
    rrect(146, 838, 732, 30, 10, INK)
    rrect(152, 842, 720, 20, 8, (240, 250, 252))
    rrect(176, 876, 672, 40, 14, (150, 205, 224))
    rect(400, 888, 224, 12, (30, 60, 90))
    eye(482, 894, 11, 0, -2)
    eye(542, 894, 11, 0, -2)

    # floor shadows
    ellipse(512, 848, 245, 26, (30, 50, 110), alpha=70)
    ellipse(235, 848, 105, 20, (30, 50, 110), alpha=70)
    ellipse(800, 848, 115, 20, (30, 50, 110), alpha=70)

    # ================= THE CAKE: birthday guest of honour =================
    ellipse(512, 842, 238, 36, INK)
    ellipse(512, 836, 228, 32, (255, 255, 255))
    rrect(326, 684, 372, 152, 26, INK)                    # bottom layer
    rrect(336, 694, 352, 132, 20, (244, 114, 160))
    rect(336, 748, 352, 24, (255, 240, 214))              # cream stripe
    rrect(356, 556, 312, 146, 26, INK)                    # top layer
    rrect(366, 566, 292, 126, 20, (255, 183, 213))
    for i in range(8):                                    # frosting drips
        circle(386 + i * 36, 578, 24, (255, 252, 246))
    rect(366, 552, 292, 30, (255, 252, 246))
    for cx in (402, 476, 548, 622):                       # cherries
        circle(cx, 560, 17, (214, 32, 64))
        circle(cx - 6, 553, 6, (255, 170, 180))
    # face: delighted, looking straight at us
    eye(462, 632, 24, 0, -3)
    eye(562, 632, 24, 0, -3)
    arc(512, 648, 34, 28, 20, 160, 9, INK)
    ellipse(512, 672, 18, 10, (232, 62, 84))
    circle(416, 662, 17, (255, 130, 160), alpha=170)
    circle(608, 662, 17, (255, 130, 160), alpha=170)
    # three lit candles = 3 a.m.
    for cx, col in ((428, (64, 190, 170)), (512, (232, 62, 84)),
                    (596, (120, 100, 230))):
        circle(cx, 448, 42, (255, 214, 90), alpha=90)
        rrect(cx - 14, 468, 28, 92, 8, INK)
        rrect(cx - 9, 473, 18, 82, 6, col)
        line(cx - 9, 500, cx + 9, 486, 8, (255, 255, 255))
        line(cx - 9, 532, cx + 9, 518, 8, (255, 255, 255))
        ellipse(cx, 444, 15, 26, (255, 170, 40))
        ellipse(cx, 450, 8, 15, (255, 232, 140))

    # ================= MILK CARTON dancing (left) =================
    line(172, 692, 138, 600, 20, INK)                     # arms up!
    line(300, 692, 356, 600, 20, INK)
    circle(136, 594, 21, (255, 255, 255))
    circle(360, 594, 22, (255, 255, 255))
    poly([(158, 606), (312, 606), (235, 516)], INK)       # gable roof
    poly([(168, 600), (302, 600), (235, 528)], (150, 205, 240))
    rrect(154, 600, 162, 240, 18, INK)
    rrect(164, 610, 142, 220, 14, (255, 255, 255))
    rect(164, 610, 142, 44, (64, 140, 230))               # blue band
    ellipse(284, 788, 26, 19, (64, 140, 230))             # cow spot
    circle(208, 700, 21, INK)  # outlined eyes: white-on-white needs a rim
    circle(264, 700, 21, INK)
    eye(208, 700, 18, 5, -3)
    eye(264, 700, 18, 5, -3)
    arc(236, 716, 26, 22, 20, 160, 8, INK)
    ellipse(236, 736, 13, 8, (232, 62, 84))
    circle(182, 730, 13, (255, 160, 180), alpha=170)
    party_hat(228, 540, 96, 100, (232, 62, 110), (255, 255, 255), tilt=-20)
    ellipse(192, 848, 38, 16, (232, 62, 84))              # dancing shoes
    ellipse(292, 824, 38, 16, (232, 62, 84))              # one foot kicked up

    # ================= CHEESE WEDGE dancing (right) =================
    line(858, 712, 882, 606, 20, INK)                     # arm up!
    circle(884, 600, 20, (255, 255, 255))
    wedge = [(692, 838), (888, 838), (888, 612)]
    poly(wedge, (255, 196, 64))
    polyline(wedge, 10, INK, close=True)
    for hx, hy, hr in ((842, 792, 26), (788, 812, 18), (858, 668, 16),
                       (742, 830, 12)):
        circle(hx, hy, hr, (240, 160, 40))
    eye(806, 724, 20, -5, -3)
    eye(858, 724, 20, -5, -3)
    arc(832, 740, 24, 20, 20, 160, 8, INK)
    ellipse(832, 758, 12, 8, (232, 62, 84))
    party_hat(862, 626, 96, 100, (150, 100, 230), (255, 214, 64), tilt=20)
    ellipse(748, 852, 38, 16, (64, 140, 230))
    ellipse(850, 852, 38, 16, (64, 140, 230))

    # ---- confetti + music notes ----
    conf_cols = [(232, 62, 84), (255, 196, 64), (64, 190, 170),
                 (120, 100, 230), (244, 114, 160), (64, 140, 230)]
    for i in range(46):
        cx = 170 + (i * 149 + 37) % 690
        cy = 410 + (i * 83 + 19) % 400
        if 340 < cx < 690 and 540 < cy < 700:
            continue  # keep the cake's face clear
        if 150 < cx < 330 and 650 < cy < 780:
            continue  # keep the milk's face clear
        if 750 < cx < 900 and 670 < cy < 800:
            continue  # keep the cheese's face clear
        col = conf_cols[i % 6]
        if i % 3 == 0:
            circle(cx, cy, 8, col)
        elif i % 3 == 1:
            line(cx - 11, cy + 7, cx + 11, cy - 7, 9, col)
        else:
            poly([(cx, cy - 12), (cx + 11, cy + 9), (cx - 11, cy + 9)], col)
    for nx, ny in ((128, 486), (902, 486), (676, 452)):
        ellipse(nx, ny, 17, 13, (70, 60, 160))
        line(nx + 15, ny - 2, nx + 15, ny - 56, 8, (70, 60, 160))
        poly([(nx + 15, ny - 56), (nx + 44, ny - 42), (nx + 15, ny - 30)],
             (70, 60, 160))

if __name__ == "__main__":
    draw()
    write_png("/output/entry.png")
