"""A tiny, earnest kitchen robot, flour-dusted, proudly hoisting a lopsided sourdough loaf.

Vector scene (polygons, ellipses, gradients) rendered supersampled and encoded as a
1024x1024 PNG with zlib and struct only - no image library inside the sandbox.
Writes /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor per axis
CW, CH = W * SS, H * SS

# ---------------------------------------------------------------- canvas
px = bytearray(CW * CH * 3)


def _clamp8(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def fill_rect(x0, y0, x1, y1, color):
    x0 = max(0, int(x0)); y0 = max(0, int(y0))
    x1 = min(CW, int(x1)); y1 = min(CH, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    r, g, b = color
    row = bytes((r, g, b)) * (x1 - x0)
    for y in range(y0, y1):
        o = (y * CW + x0) * 3
        px[o:o + len(row)] = row


def vgrad(x0, y0, x1, y1, c_top, c_bot, alpha=1.0):
    """vertical gradient rectangle"""
    x0 = max(0, int(x0)); y0 = max(0, int(y0))
    x1 = min(CW, int(x1)); y1 = min(CH, int(y1))
    span = max(1, y1 - y0)
    for y in range(y0, y1):
        f = (y - y0) / span
        col = tuple(_clamp8(c_top[k] + (c_bot[k] - c_top[k]) * f) for k in range(3))
        if alpha >= 1.0:
            row = bytes(col) * (x1 - x0)
            o = (y * CW + x0) * 3
            px[o:o + len(row)] = row
        else:
            for x in range(x0, x1):
                o = (y * CW + x) * 3
                for k in range(3):
                    px[o + k] = _clamp8(px[o + k] + (col[k] - px[o + k]) * alpha)


def rgrad(cx, cy, radius, c_in, c_out):
    """radial glow, painted only inside its disc"""
    cx *= SS; cy *= SS; radius *= SS
    r_in, g_in, b_in = c_in
    r_out, g_out, b_out = c_out
    x0 = max(0, int(cx - radius)); x1 = min(CW, int(cx + radius))
    y0 = max(0, int(cy - radius)); y1 = min(CH, int(cy + radius))
    for y in range(y0, y1):
        dy = y - cy
        for x in range(x0, x1):
            dx = x - cx
            d = math.sqrt(dx * dx + dy * dy)
            if d > radius:
                continue
            f = d / radius
            o = (y * CW + x) * 3
            px[o] = _clamp8(r_in + (r_out - r_in) * f)
            px[o + 1] = _clamp8(g_in + (g_out - g_in) * f)
            px[o + 2] = _clamp8(b_in + (b_out - b_in) * f)


def _edge(ax, ay, bx, by, x, y):
    return (x - ax) * (by - ay) - (y - ay) * (bx - ax)


def fill_poly(points, color, alpha=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    if len(pts) < 3:
        return
    ys = [p[1] for p in pts]
    y0 = max(0, int(min(ys))); y1 = min(CH, int(max(ys)) + 1)
    r, g, b = color
    n = len(pts)
    for y in range(y0, y1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if (ay <= yc < by) or (by <= yc < ay):
                xs.append(ax + (yc - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            x_start = max(0, int(xs[k] + 0.5))
            x_end = min(CW, int(xs[k + 1] + 0.5))
            for x in range(x_start, x_end):
                o = (y * CW + x) * 3
                if alpha >= 1.0:
                    px[o] = r; px[o + 1] = g; px[o + 2] = b
                else:
                    px[o] = _clamp8(px[o] + (r - px[o]) * alpha)
                    px[o + 1] = _clamp8(px[o + 1] + (g - px[o + 1]) * alpha)
                    px[o + 2] = _clamp8(px[o + 2] + (b - px[o + 2]) * alpha)


def fill_ellipse(cx, cy, rx, ry, color, alpha=1.0):
    cx *= SS; cy *= SS; rx *= SS; ry *= SS
    x0 = max(0, int(cx - rx)); x1 = min(CW, int(cx + rx) + 1)
    y0 = max(0, int(cy - ry)); y1 = min(CH, int(cy + ry) + 1)
    r, g, b = color
    irx = 1.0 / (rx * rx); iry = 1.0 / (ry * ry)
    for y in range(y0, y1):
        dy = y - cy
        for x in range(x0, x1):
            dx = x - cx
            if dx * dx * irx + dy * dy * iry <= 1.0:
                o = (y * CW + x) * 3
                if alpha >= 1.0:
                    px[o] = r; px[o + 1] = g; px[o + 2] = b
                else:
                    px[o] = _clamp8(px[o] + (r - px[o]) * alpha)
                    px[o + 1] = _clamp8(px[o + 1] + (g - px[o + 1]) * alpha)
                    px[o + 2] = _clamp8(px[o + 2] + (b - px[o + 2]) * alpha)


def thick_line(x0, y0, x1, y1, width, color, alpha=1.0):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * width / 2, dx / L * width / 2
    fill_poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color, alpha)
    fill_ellipse(x0, y0, width / 2, width / 2, color, alpha)
    fill_ellipse(x1, y1, width / 2, width / 2, color, alpha)


def soft_disc(cx, cy, radius, color, alpha_max=0.6, power=2.0):
    cx *= SS; cy *= SS; radius *= SS
    r, g, b = color
    x0 = max(0, int(cx - radius)); x1 = min(CW, int(cx + radius) + 1)
    y0 = max(0, int(cy - radius)); y1 = min(CH, int(cy + radius) + 1)
    for y in range(y0, y1):
        dy = y - cy
        for x in range(x0, x1):
            dx = x - cx
            d = math.sqrt(dx * dx + dy * dy) / radius
            if d >= 1.0:
                continue
            a = alpha_max * (1.0 - d) ** power
            o = (y * CW + x) * 3
            px[o] = _clamp8(px[o] + (r - px[o]) * a)
            px[o + 1] = _clamp8(px[o + 1] + (g - px[o + 1]) * a)
            px[o + 2] = _clamp8(px[o + 2] + (b - px[o + 2]) * a)


def flour_speck(x, y, r, alpha):
    fill_ellipse(x, y, r, r * 0.8, (255, 253, 246), alpha)


# ---------------------------------------------------------------- palette
WALL_TOP = (238, 201, 160)
WALL_BOT = (214, 166, 122)
COUNTER = (176, 116, 70)
COUNTER_EDGE = (140, 88, 52)
FLOOR = (150, 96, 60)
WINDOW = (168, 214, 232)
WINDOW_LIGHT = (222, 243, 250)
SUN = (255, 238, 178)
CABINET = (196, 140, 92)
CABINET_DARK = (160, 108, 68)
BODY = (232, 233, 238)
BODY_SHADE = (188, 192, 206)
BODY_DARK = (150, 156, 176)
PANEL = (212, 214, 222)
EYE_GLOW = (255, 214, 120)
EYE = (255, 246, 208)
APRON = (214, 92, 78)
APRON_DARK = (176, 66, 58)
CRUST = (198, 132, 66)
CRUST_LIGHT = (232, 178, 104)
CRUST_DARK = (156, 96, 46)
SCORE = (243, 214, 164)
FLOUR = (252, 250, 242)
BOARD = (222, 190, 140)
BOARD_EDGE = (176, 140, 96)

# ---------------------------------------------------------------- kitchen
vgrad(0, 0, W, 640, WALL_TOP, WALL_BOT)
fill_rect(0, 640, W, H, FLOOR)
fill_rect(0, 620, W, 660, COUNTER_EDGE)
fill_rect(0, 636, W, 664, COUNTER)

# warm window with soft light
fill_poly([(700, 120), (940, 120), (940, 400), (700, 400)], (246, 226, 190))
fill_poly([(716, 136), (924, 136), (924, 384), (716, 384)], WINDOW)
vgrad(716, 136, 924, 384, WINDOW_LIGHT, WINDOW)
fill_ellipse(860, 200, 44, 44, SUN, 0.85)
fill_rect(812, 136, 828, 384, (246, 226, 190))
fill_rect(716, 252, 924, 268, (246, 226, 190))
fill_rect(692, 112, 948, 128, (166, 112, 72))
fill_rect(692, 392, 948, 408, (166, 112, 72))
fill_rect(684, 120, 700, 400, (166, 112, 72))
fill_rect(940, 120, 956, 400, (166, 112, 72))

# a small shelf with jars on the left
fill_rect(70, 300, 300, 318, CABINET_DARK)
for jx, jw, jh, jc in ((96, 52, 76, (196, 128, 92)), (168, 44, 64, (140, 176, 150)), (228, 50, 84, (206, 172, 104))):
    fill_rect(jx, 300 - jh, jx + jw, 300, jc)
    fill_rect(jx - 4, 300 - jh - 10, jx + jw + 4, 300 - jh, (120, 82, 54))
    fill_ellipse(jx + jw / 2, 300 - jh - 14, 6, 5, (120, 82, 54))

# a flour bag knocked over on the counter, left
fill_poly([(40, 520), (150, 500), (192, 590), (70, 620)], (238, 226, 206))
fill_poly([(40, 520), (150, 500), (160, 528), (52, 550)], (214, 200, 178))
fill_poly([(150, 500), (192, 590), (206, 584), (168, 496)], (206, 190, 168))
fill_ellipse(186, 590, 26, 10, FLOUR, 0.9)
fill_poly([(56, 540), (120, 528), (124, 548), (60, 560)], (150, 92, 78))
for sx, sy in ((30, 600), (70, 612), (110, 600), (150, 622), (20, 640)):
    flour_speck(sx, sy, 5, 0.7)

# a mug on the right of the counter
fill_ellipse(880, 600, 46, 16, (120, 70, 50), 0.5)
fill_poly([(842, 520), (918, 520), (908, 600), (852, 600)], (112, 150, 168))
fill_ellipse(880, 520, 38, 12, (86, 122, 140))
fill_ellipse(880, 520, 30, 8, (66, 48, 36))
fill_ellipse(880, 519, 28, 7, (150, 110, 76))
thick_line(918, 540, 944, 566, 9, (112, 150, 168))
thick_line(944, 566, 916, 584, 9, (112, 150, 168))

# oven behind the robot, right side
fill_rect(760, 440, 980, 640, CABINET)
fill_rect(772, 452, 968, 520, (110, 96, 92))
fill_rect(772, 452, 968, 470, (86, 74, 72))
fill_ellipse(800, 486, 10, 10, (255, 176, 96))
fill_ellipse(870, 486, 10, 10, (255, 176, 96))
fill_ellipse(940, 486, 10, 10, (255, 176, 96))
fill_rect(790, 536, 950, 548, (146, 100, 64))
fill_rect(790, 562, 950, 574, (146, 100, 64))

# ---------------------------------------------------------------- flour dust in the air
soft_disc(470, 420, 120, (255, 250, 238), 0.35, 1.6)
soft_disc(610, 360, 90, (255, 250, 238), 0.25, 1.6)
soft_disc(400, 560, 80, (255, 250, 238), 0.22, 1.6)
for i, (fx, fy, fr) in enumerate(((430, 370, 6), (520, 330, 4), (600, 400, 5), (380, 470, 4),
                                 (560, 470, 3), (640, 320, 3), (470, 300, 3), (350, 380, 3))):
    flour_speck(fx, fy, fr, 0.55)

# ---------------------------------------------------------------- robot
RX = 400  # robot centre
# shadow on the counter
fill_ellipse(RX, 664, 190, 30, (110, 66, 40), 0.45)

# legs + feet
fill_poly([(RX - 70, 590), (RX - 20, 590), (RX - 26, 646), (RX - 76, 646)], BODY_SHADE)
fill_poly([(RX + 20, 590), (RX + 70, 590), (RX + 76, 646), (RX + 26, 646)], BODY_SHADE)
fill_ellipse(RX - 52, 656, 44, 20, BODY_DARK)
fill_ellipse(RX + 52, 656, 44, 20, BODY_DARK)
fill_ellipse(RX - 52, 650, 40, 16, (206, 210, 222))
fill_ellipse(RX + 52, 650, 40, 16, (206, 210, 222))

# body (rounded box via polygon + ellipse caps)
fill_poly([(RX - 96, 430), (RX + 96, 430), (RX + 96, 600), (RX - 96, 600)], BODY)
fill_ellipse(RX, 430, 96, 36, BODY)
fill_ellipse(RX, 600, 96, 36, BODY)
# body shading right side
fill_poly([(RX + 40, 430), (RX + 96, 430), (RX + 96, 600), (RX + 40, 600)], BODY_SHADE, 0.55)
fill_ellipse(RX, 430, 96, 36, BODY_SHADE, 0.25)

# apron
fill_poly([(RX - 70, 470), (RX + 70, 470), (RX + 82, 604), (RX - 82, 604)], APRON)
fill_ellipse(RX, 604, 82, 24, APRON)
fill_poly([(RX - 46, 470), (RX - 30, 470), (RX - 34, 440), (RX - 50, 440)], APRON_DARK)
fill_poly([(RX + 46, 470), (RX + 30, 470), (RX + 34, 440), (RX + 50, 440)], APRON_DARK)
# apron pocket + flour on it
fill_poly([(RX - 40, 520), (RX + 40, 520), (RX + 34, 566), (RX - 34, 566)], APRON_DARK)
fill_ellipse(RX, 520, 40, 10, APRON_DARK)
for fx, fy, fr in ((RX - 30, 500, 7), (RX - 8, 512, 5), (RX + 22, 498, 6), (RX + 34, 540, 4)):
    flour_speck(fx, fy, fr, 0.8)

# chest gauge
fill_ellipse(RX, 404, 30, 30, BODY_DARK)
fill_ellipse(RX, 404, 24, 24, (120, 190, 210))
fill_ellipse(RX, 404, 18, 18, (176, 226, 238))
fill_ellipse(RX - 6, 398, 6, 4, (236, 250, 252), 0.9)

# neck + head
fill_rect(RX - 26, 340, RX + 26, 372, BODY_DARK)
fill_ellipse(RX, 262, 112, 100, BODY)
fill_ellipse(RX, 262, 112, 100, BODY_SHADE, 0.18)
# head screen (face plate), slightly tilted with pride
fill_ellipse(RX, 270, 86, 66, (58, 62, 78))
fill_ellipse(RX, 266, 78, 58, (78, 84, 104))
# one squinting glowing eye + one wide hopeful eye
soft_disc(RX - 34, 260, 46, EYE_GLOW, 0.55, 1.8)
fill_ellipse(RX - 34, 260, 20, 22, EYE)
fill_ellipse(RX - 34, 260, 11, 12, (120, 84, 40))
fill_ellipse(RX - 37, 255, 5, 5, (255, 255, 255), 0.9)
# squinting eye: a happy arc squeezed
thick_line(RX + 18, 268, RX + 40, 254, 9, EYE)
thick_line(RX + 40, 254, RX + 60, 268, 9, EYE)
# tiny smile
thick_line(RX - 12, 300, RX + 2, 308, 7, (214, 220, 236))
thick_line(RX + 2, 308, RX + 16, 300, 7, (214, 220, 236))
# antenna with a flour puff
fill_rect(RX - 4, 150, RX + 4, 176, BODY_DARK)
fill_ellipse(RX, 146, 16, 16, (255, 186, 90))
fill_ellipse(RX, 141, 10, 8, (255, 226, 160))
fill_ellipse(RX, 140, 5, 4, (255, 255, 240), 0.9)

# flour dusted on head + shoulders
for fx, fy, fr in ((RX - 70, 210, 8), (RX - 50, 190, 6), (RX + 60, 200, 7), (RX + 84, 230, 5),
                   (RX - 90, 250, 5), (RX + 30, 176, 5), (RX - 10, 180, 4)):
    flour_speck(fx, fy, fr, 0.75)

# ---------------------------------------------------------------- arms hoisting the loaf
# left arm (robot's right), bent up
fill_poly([(RX - 96, 470), (RX - 130, 470), (RX - 150, 260), (RX - 120, 252)], BODY)
fill_ellipse(RX - 128, 452, 26, 26, BODY)
fill_ellipse(RX - 120, 470, 18, 18, BODY_DARK)
fill_poly([(RX - 150, 260), (RX - 120, 252), (RX - 118, 220), (RX - 148, 228)], BODY_SHADE)
# right arm
fill_poly([(RX + 96, 470), (RX + 130, 470), (RX + 150, 260), (RX + 120, 252)], BODY)
fill_ellipse(RX + 128, 452, 26, 26, BODY)
fill_ellipse(RX + 120, 470, 18, 18, BODY_DARK)
fill_poly([(RX + 150, 260), (RX + 120, 252), (RX + 118, 220), (RX + 148, 228)], BODY_SHADE)

# hands (claws) on the board
fill_ellipse(RX - 134, 206, 26, 22, BODY_DARK)
fill_ellipse(RX + 134, 206, 26, 22, BODY_DARK)
fill_ellipse(RX - 134, 202, 22, 18, (206, 210, 222))
fill_ellipse(RX + 134, 202, 22, 18, (206, 210, 222))

# ---------------------------------------------------------------- cutting board + lopsided loaf
fill_poly([(RX - 150, 176), (RX + 158, 194), (RX + 140, 220), (RX - 162, 202)], BOARD)
fill_poly([(RX - 150, 176), (RX + 158, 194), (RX + 156, 200), (RX - 150, 182)], (240, 212, 166))
fill_poly([(RX - 162, 202), (RX + 140, 220), (RX + 138, 228), (RX - 160, 210)], BOARD_EDGE)

# loaf: a fat oval leaning heavily to the right, bulging top
loaf_pts = []
for i in range(48):
    a = 2 * math.pi * i / 48
    # base ellipse, wider than tall, sagging bottom
    x = math.cos(a) * 120
    y = math.sin(a) * 54
    if y < 0:
        y *= 1.22  # taller top
    # sag on the left, droop to the right
    x += 6 * math.sin(a * 2)
    y += 14 * math.sin(a) * 0.5
    # lean: rotate a bit
    ang = math.radians(-12)
    xr = x * math.cos(ang) - y * math.sin(ang)
    yr = x * math.sin(ang) + y * math.cos(ang)
    loaf_pts.append((RX + 6 + xr, 144 + yr))
fill_poly(loaf_pts, CRUST)
# lighter top face
top_pts = []
for i in range(48):
    a = 2 * math.pi * i / 48
    x = math.cos(a) * 104
    y = math.sin(a) * 40
    if y < 0:
        y *= 1.1
    ang = math.radians(-12)
    xr = x * math.cos(ang) - y * math.sin(ang)
    yr = x * math.sin(ang) + y * math.cos(ang)
    top_pts.append((RX + 4 + xr, 128 + yr))
fill_poly(top_pts, CRUST_LIGHT)
# bottom shade
fill_ellipse(RX + 8, 176, 100, 16, CRUST_DARK, 0.45)
# score marks: three slashes on the top
thick_line(RX - 60, 120, RX - 20, 106, 10, SCORE, 0.9)
thick_line(RX - 30, 116, RX + 10, 102, 10, SCORE, 0.9)
thick_line(RX, 112, RX + 40, 98, 10, SCORE, 0.9)
# flour dusting on the crust
for fx, fy, fr in ((RX - 70, 102, 9), (RX - 10, 92, 7), (RX + 50, 106, 8), (RX + 90, 130, 6),
                   (RX - 100, 136, 6), (RX + 20, 84, 5)):
    flour_speck(fx, fy, fr, 0.7)

# proud halo / warm glow behind the robot's head
soft_disc(RX, 250, 220, (255, 226, 160), 0.18, 2.0)

# warm vignette: darken the corners so the robot and the loaf hold the eye
_vx, _vy = W / 2, H / 2
_vmax = math.hypot(_vx, _vy)
for _y in range(0, H, 4):
    for _x in range(0, W, 4):
        _d = math.hypot(_x - _vx, _y - _vy) / _vmax
        _a = 0.42 * max(0.0, _d - 0.55) ** 1.4
        if _a <= 0.0:
            continue
        for _yy in range(_y, min(H, _y + 4)):
            _o = (_yy * W + _x) * 3
            for _xx in range(_x, min(W, _x + 4)):
                px[_o] = _clamp8(px[_o] * (1 - _a))
                px[_o + 1] = _clamp8(px[_o + 1] * (1 - _a))
                px[_o + 2] = _clamp8(px[_o + 2] * (1 - _a))
                _o += 3

# ---------------------------------------------------------------- downscale + encode
stride = CW * 3
rows = []
for y in range(H):
    row = bytearray(W * 3)
    base = y * SS * stride
    for x in range(W):
        o = base + x * SS * 3
        row[x * 3] = (px[o] + px[o + 3] + px[o + stride] + px[o + stride + 3]) >> 2
        row[x * 3 + 1] = (px[o + 1] + px[o + 4] + px[o + stride + 1] + px[o + stride + 4]) >> 2
        row[x * 3 + 2] = (px[o + 2] + px[o + 5] + px[o + stride + 2] + px[o + stride + 5]) >> 2
    rows.append(b"\x00" + bytes(row))
raw = b"".join(rows)


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


png = (b"\x89PNG\r\n\x1a\n"
       + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(raw, 9))
       + chunk(b"IEND", b""))

out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
os.makedirs(out_dir, exist_ok=True)
with open(os.path.join(out_dir, "entry.png"), "wb") as f:
    f.write(png)
print(f"entry.png {len(png)} bytes")
