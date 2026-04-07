#!/usr/bin/env python3
"""
First-Person Maze Explorer — PNG Edition
Renders a real PNG image each step using Pillow + DDA raycasting.
State persists in maze_state.json between calls.

Usage:
    python maze_game.py init     — start / reset
    python maze_game.py w        — step forward
    python maze_game.py a        — turn left 90°
    python maze_game.py d        — turn right 90°
    python maze_game.py s        — step backward
    python maze_game.py look     — view without moving
"""
import sys, math, json, os, base64

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("Pillow not found. Run:  venv/bin/pip install Pillow")
    sys.exit(1)

# ── 6×6 Maze  (1=wall  0=open) ───────────────────────────────────────────────
MAZE = [
    [1, 1, 1, 1, 1, 1],
    [1, 0, 0, 1, 0, 1],
    [1, 0, 1, 0, 0, 1],
    [1, 0, 0, 0, 1, 1],
    [1, 1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1, 1],
]
MAZE_W, MAZE_H = 6, 6
EXIT       = (4, 4)
STATE_FILE = 'maze_state.json'
IMAGE_OUT  = 'maze_view.png'

# ── Canvas dimensions ─────────────────────────────────────────────────────────
VIEW_W   = 640    # first-person view width  (px)
VIEW_H   = 400    # first-person view height (px)
PANEL_W  = 220    # right panel: minimap + info
STATUS_H = 46     # bottom status bar
IMG_W    = VIEW_W + PANEL_W
IMG_H    = VIEW_H + STATUS_H
CELL_PX  = 28     # minimap pixels per maze cell

# ── Colour palette ────────────────────────────────────────────────────────────
BG          = (8,   8,  12)
CEIL_TOP    = (6,   6,  42)
CEIL_BOT    = (22,  22,  80)
FLOOR_TOP   = (48,  40,  22)
FLOOR_BOT   = (18,  14,   7)
WALL_NS     = (215, 175, 110)   # N/S walls — brighter face
WALL_EW     = (155, 115,  65)   # E/W walls — darker face
FOG_COL     = BG
PANEL_BG    = (13,  10,   8)
MAP_WALL    = (72,  56,  30)
MAP_FLOOR   = (28,  22,  10)
PLAYER_COL  = (0,  210, 255)
EXIT_COL    = (0,  255,  80)
STATUS_BG   = (10,   8,   6)
STATUS_TXT  = (220, 190, 130)
WIN_BAND    = (0,   45,  10)
WIN_TXT     = (0,  255, 100)
CROSS_COL   = (220, 220, 220)
DIVIDER     = (45,  38,  18)

# ── Raycasting engine ─────────────────────────────────────────────────────────
FOV       = math.pi / 3   # 60°
MAX_DEPTH = 14
TAU       = math.pi * 2


def is_wall(x: float, y: float) -> bool:
    cx, cy = int(x), int(y)
    return not (0 <= cx < MAZE_W and 0 <= cy < MAZE_H) or bool(MAZE[cy][cx])


def cast_dda(px: float, py: float, angle: float):
    """
    DDA raycaster.
    Returns (perp_dist, side) where side=0 → hit E/W wall, side=1 → hit N/S wall.
    """
    rdx, rdy = math.cos(angle), math.sin(angle)
    mx,  my  = int(px), int(py)

    ddx = 1e30 if abs(rdx) < 1e-10 else abs(1.0 / rdx)
    ddy = 1e30 if abs(rdy) < 1e-10 else abs(1.0 / rdy)

    sx  = -1 if rdx < 0 else 1
    sy  = -1 if rdy < 0 else 1
    sdx = (px - mx) * ddx   if rdx < 0 else (mx + 1 - px) * ddx
    sdy = (py - my) * ddy   if rdy < 0 else (my + 1 - py) * ddy

    for _ in range(MAX_DEPTH * 12):
        if sdx < sdy:
            sdx += ddx;  mx += sx;  side = 0
        else:
            sdy += ddy;  my += sy;  side = 1
        if is_wall(mx, my):
            d = (mx - px + (1 - sx) / 2) / rdx if side == 0 \
                else (my - py + (1 - sy) / 2) / rdy
            return abs(d), side
    return float(MAX_DEPTH), 0


def facing_delta(angle: float):
    a = (round(angle / (math.pi / 2)) * (math.pi / 2)) % TAU
    if   abs(a - 0)           < 0.01: return ( 1,  0)
    elif abs(a - math.pi / 2) < 0.01: return ( 0,  1)
    elif abs(a - math.pi)     < 0.01: return (-1,  0)
    else:                             return ( 0, -1)


# ── Colour helpers ────────────────────────────────────────────────────────────

def lerp(a, b, t):
    return int(a + (b - a) * t)

def lc(c1, c2, t):
    return (lerp(c1[0], c2[0], t),
            lerp(c1[1], c2[1], t),
            lerp(c1[2], c2[2], t))

def apply_fog(color, dist, max_dist=9.0):
    t = min(1.0, (dist / max_dist) ** 1.6)
    return lc(color, FOG_COL, t)


# ── Font helpers ──────────────────────────────────────────────────────────────

def load_font(size: int):
    candidates = [
        '/System/Library/Fonts/Helvetica.ttc',
        '/System/Library/Fonts/SFNSMono.ttf',
        '/System/Library/Fonts/Arial.ttf',
        '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/usr/share/fonts/TTF/DejaVuSans.ttf',
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def text_wh(draw, text, font):
    try:
        bb = draw.textbbox((0, 0), text, font=font)
        return bb[2] - bb[0], bb[3] - bb[1]
    except AttributeError:
        return draw.textsize(text, font=font)  # older Pillow


def draw_center(draw, cx, cy, text, font, fill):
    w, h = text_wh(draw, text, font)
    draw.text((cx - w // 2, cy - h // 2), text, fill=fill, font=font)


# ── Image renderer ────────────────────────────────────────────────────────────

def render_image(px, py, angle, won, moves, msg=''):
    img  = Image.new('RGB', (IMG_W, IMG_H), BG)
    draw = ImageDraw.Draw(img)
    mid  = VIEW_H // 2

    font_sm = load_font(13)
    font_md = load_font(15)
    font_lg = load_font(24)

    # ── 1. Ceiling gradient ───────────────────────────────────────────────────
    for y in range(mid):
        draw.line([(0, y), (VIEW_W - 1, y)],
                  fill=lc(CEIL_TOP, CEIL_BOT, y / mid))

    # ── 2. Floor gradient ─────────────────────────────────────────────────────
    for y in range(mid, VIEW_H):
        draw.line([(0, y), (VIEW_W - 1, y)],
                  fill=lc(FLOOR_TOP, FLOOR_BOT, (y - mid) / mid))

    # ── 3. Wall columns (DDA) ─────────────────────────────────────────────────
    for x in range(VIEW_W):
        ray_a        = angle - FOV / 2 + (x / VIEW_W) * FOV
        dist, side   = cast_dda(px, py, ray_a)
        dist         = max(0.001, dist * math.cos(ray_a - angle))  # fisheye fix

        wall_h = int(VIEW_H / dist)
        top    = max(0,        mid - wall_h // 2)
        bot    = min(VIEW_H - 1, mid + wall_h // 2)

        base  = WALL_NS if side == 1 else WALL_EW
        color = apply_fog(base, dist)
        draw.line([(x, top), (x, bot)], fill=color)

    # ── 4. Crosshair ──────────────────────────────────────────────────────────
    cx, cy = VIEW_W // 2, VIEW_H // 2
    draw.line([(cx - 12, cy), (cx + 12, cy)], fill=CROSS_COL, width=1)
    draw.line([(cx, cy - 12), (cx, cy + 12)], fill=CROSS_COL, width=1)

    # ── 5. Win banner ─────────────────────────────────────────────────────────
    if won:
        bh = 58
        draw.rectangle([(0, mid - bh // 2), (VIEW_W, mid + bh // 2)],
                       fill=WIN_BAND)
        draw_center(draw, VIEW_W // 2, mid,
                    '★  YOU FOUND THE EXIT!  ★', font_lg, WIN_TXT)

    # ── 6. Right panel ────────────────────────────────────────────────────────
    draw.rectangle([(VIEW_W, 0), (IMG_W - 1, VIEW_H)], fill=PANEL_BG)
    draw.line([(VIEW_W, 0), (VIEW_W, VIEW_H)], fill=DIVIDER, width=2)

    draw_center(draw, VIEW_W + PANEL_W // 2, 16, 'MINIMAP', font_md, PLAYER_COL)

    # Minimap cells
    ox = VIEW_W + (PANEL_W - MAZE_W * CELL_PX) // 2
    oy = 34

    for gy in range(MAZE_H):
        for gx in range(MAZE_W):
            rx = ox + gx * CELL_PX
            ry = oy + gy * CELL_PX
            fill = MAP_WALL if MAZE[gy][gx] else MAP_FLOOR
            draw.rectangle([(rx, ry), (rx + CELL_PX - 2, ry + CELL_PX - 2)],
                           fill=fill)
            if (gx, gy) == EXIT:
                m = 5
                draw.rectangle(
                    [(rx + m, ry + m), (rx + CELL_PX - 2 - m, ry + CELL_PX - 2 - m)],
                    fill=EXIT_COL)

    # Player dot + facing ray
    pcx = ox + px * CELL_PX
    pcy = oy + py * CELL_PX
    pr  = 5
    draw.ellipse([(pcx - pr, pcy - pr), (pcx + pr, pcy + pr)], fill=PLAYER_COL)
    ex  = pcx + math.cos(angle) * CELL_PX * 0.85
    ey  = pcy + math.sin(angle) * CELL_PX * 0.85
    draw.line([(pcx, pcy), (ex, ey)], fill=PLAYER_COL, width=2)

    # Info lines
    deg    = math.degrees(angle) % 360
    iy     = oy + MAZE_H * CELL_PX + 14
    info   = [
        (f'Pos   ({px:.1f}, {py:.1f})', STATUS_TXT),
        (f'Dir   {deg:.0f}°',           STATUS_TXT),
        (f'Moves {moves}',              EXIT_COL),
        ('',                            STATUS_TXT),
        ('w  forward',    STATUS_TXT),
        ('s  backward',   STATUS_TXT),
        ('a  turn left',  STATUS_TXT),
        ('d  turn right', STATUS_TXT),
        ('',              STATUS_TXT),
        ('Goal:  [E]',    EXIT_COL),
    ]
    for i, (txt, clr) in enumerate(info):
        draw.text((VIEW_W + 12, iy + i * 17), txt, fill=clr, font=font_sm)

    # ── 7. Status bar ─────────────────────────────────────────────────────────
    draw.rectangle([(0, VIEW_H), (IMG_W - 1, IMG_H - 1)], fill=STATUS_BG)
    draw.line([(0, VIEW_H), (IMG_W, VIEW_H)], fill=DIVIDER, width=1)
    bar = f'  Pos ({px:.1f},{py:.1f})   Dir {deg:.0f}°   Moves {moves}'
    if msg:
        bar += f'   │   {msg}'
    draw.text((12, VIEW_H + STATUS_H // 2 - 7), bar[:110],
              fill=STATUS_TXT, font=font_sm)

    return img


# ── Terminal display ──────────────────────────────────────────────────────────

def show_image(path: str):
    """
    Display image inline (iTerm2 / Kitty) or open with the OS viewer.
    """
    term  = os.environ.get('TERM_PROGRAM', '')
    tterm = os.environ.get('TERM', '')

    if term == 'iTerm.app':
        with open(path, 'rb') as f:
            data = base64.b64encode(f.read()).decode()
        sys.stdout.write(
            f'\033]1337;File=inline=1;width={IMG_W}px'
            f';preserveAspectRatio=1:{data}\a\n')
        sys.stdout.flush()
        return

    if tterm == 'xterm-kitty':
        os.system(f'kitty +kitten icat "{path}"')
        return

    # Fallback — open with OS default viewer
    print(f'Image saved → {path}')
    if sys.platform == 'darwin':
        os.system(f'open "{path}"')
    else:
        os.system(f'xdg-open "{path}" 2>/dev/null &')


# ── State helpers ─────────────────────────────────────────────────────────────

def new_state():
    return {'px': 1.5, 'py': 1.5, 'angle': 0.0, 'moves': 0, 'won': False}

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            return json.load(f)
    return None

def save_state(s):
    with open(STATE_FILE, 'w') as f:
        json.dump(s, f, indent=2)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    cmd = sys.argv[1].lower() if len(sys.argv) > 1 else 'look'

    if cmd == 'init':
        state = new_state()
        save_state(state)
        msg = 'New game started — find [E] on the minimap!'
    else:
        state = load_state()
        if state is None:
            print('No saved game.  Run:  python maze_game.py init')
            sys.exit(1)
        msg = ''

        if state['won']:
            msg = 'Already won! Run init to play again.'

        elif cmd in ('w', 'forward'):
            dx, dy = facing_delta(state['angle'])
            nx, ny = state['px'] + dx, state['py'] + dy
            if not is_wall(nx, ny):
                state['px'], state['py'] = nx, ny
                state['moves'] += 1
                msg = 'Stepped forward.'
            else:
                msg = 'Wall ahead — blocked!'

        elif cmd in ('s', 'back'):
            dx, dy = facing_delta(state['angle'])
            nx, ny = state['px'] - dx, state['py'] - dy
            if not is_wall(nx, ny):
                state['px'], state['py'] = nx, ny
                state['moves'] += 1
                msg = 'Stepped backward.'
            else:
                msg = 'Wall behind — blocked!'

        elif cmd in ('a', 'left'):
            state['angle'] = (state['angle'] - math.pi / 2) % TAU
            state['moves'] += 1
            msg = 'Turned left.'

        elif cmd in ('d', 'right'):
            state['angle'] = (state['angle'] + math.pi / 2) % TAU
            state['moves'] += 1
            msg = 'Turned right.'

        elif cmd == 'look':
            msg = 'Looking around.'

        else:
            msg = f'Unknown command "{cmd}".  Use: w a d s look init'

        if (int(state['px']), int(state['py'])) == EXIT and not state['won']:
            state['won'] = True
            msg = '★ YOU FOUND THE EXIT! Congratulations! ★'

        save_state(state)

    img = render_image(state['px'], state['py'], state['angle'],
                       state['won'], state['moves'], msg)
    img.save(IMAGE_OUT)
    show_image(IMAGE_OUT)
    print(msg)


if __name__ == '__main__':
    main()
