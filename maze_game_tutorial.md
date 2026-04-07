# 🏰 Maze Game — Player Tutorial

A first-person 3D maze game rendered as a real PNG image each step.
State is saved between CLI calls so you play one move at a time.

---

## ⚠️ Note for AI agents (Claude / pi)

> **This game is designed to be played step-by-step through the CLI.**
>
> After every command, a PNG image is saved to `maze_view.png`.
> **Use the `read` tool to read and view `maze_view.png` after each move**,
> then decide your next step based on what you see.
>
> Do NOT batch all moves at once — read the image, think, then act.
>
> **Workflow each turn:**
> 1. Run a move command via `bash` tool
> 2. Use the `read` tool on `maze_view.png` to see the rendered view
> 3. Analyse the first-person view + minimap
> 4. Decide the next move and repeat

---

## Requirements

- Python 3
- Pillow (pre-installed in the project virtualenv)

---

## How to Start

```bash
venv/bin/python maze_game.py init
```

Then immediately read the image to see your starting position:

```
→ read maze_view.png
```

---

## Controls

Each command is a **single CLI call**. After every call, `maze_view.png` is updated.

| Command | Action |
|---------|--------|
| `venv/bin/python maze_game.py w` | Step forward one cell |
| `venv/bin/python maze_game.py s` | Step backward one cell |
| `venv/bin/python maze_game.py a` | Turn left 90° |
| `venv/bin/python maze_game.py d` | Turn right 90° |
| `venv/bin/python maze_game.py look` | Re-render view without moving |
| `venv/bin/python maze_game.py init` | Reset / start a new game |

---

## Reading the Image

Every command renders a PNG image (`maze_view.png`) with three sections:

```
┌─────────────────────────────────────┬───────────────────┐
│                                     │  MINIMAP          │
│                                     │  (6×6 grid)       │
│        First-Person 3D View         │                   │
│        (640 × 400 px)               │  cyan dot = you   │
│        DDA raycasted walls          │  green square = E │
│        with distance fog            │                   │
│                                     │  Pos / Dir / Moves│
│                                     │  w s a d controls │
├─────────────────────────────────────┴───────────────────┤
│  Status bar — Pos (x,y)  Dir °  Moves N  │  last action │
└─────────────────────────────────────────────────────────┘
```

### First-Person View (left, 640×400)
| What you see | Meaning |
|---|---|
| Solid tan/stone wall filling most of the screen | You are very close to a wall |
| Thin wall strip in the middle, open space above/below | Long corridor ahead |
| Blue-black gradient at top | Ceiling |
| Brown/earthy gradient at bottom | Floor |
| `+` crosshair in the center | Your aim point |
| Green banner `★ YOU FOUND THE EXIT! ★` | You won! |

**Rule of thumb:** The taller the wall stripe → the closer the wall. Open space = corridor ahead.

### Minimap (right panel)
| Element | Meaning |
|---|---|
| Dark brown squares | Walls |
| Dark open squares | Walkable floor |
| Cyan dot + line | Your position and facing direction |
| Green square | Exit `[E]` — your goal |

### Status Bar (bottom strip)
Shows `Pos (x, y)`, `Dir °`, `Moves N`, and the result of the last action.

- `Dir 0°` = facing **East**
- `Dir 90°` = facing **South**
- `Dir 180°` = facing **West**
- `Dir 270°` = facing **North**

---

## The Maze Layout

6×6 grid. Start at top-left, exit at bottom-right.

```
██████████████   col → 0  1  2  3  4  5
██    ██  ██
██  ██    ██     ← start: col 1, row 1  (pos 1.5, 1.5)
██      ████
████    E  ██    ← exit:  col 4, row 4  (pos 4.5, 4.5)
██████████████
```

- Movement snaps to **90° increments** (N / E / S / W only)
- One move = **one full cell**
- Walking into a wall does nothing — status bar will say `Wall ahead — blocked!`

---

## Example Playthrough (Spoiler — Optimal 10-move solution)

<details>
<summary>Click to reveal</summary>

```bash
venv/bin/python maze_game.py init  # spawn at (1.5,1.5) facing East
# → read maze_view.png             wall ahead, need to turn south

venv/bin/python maze_game.py d     # turn right → South ▼
# → read maze_view.png             open corridor going down

venv/bin/python maze_game.py w     # step → (1.5, 2.5)
venv/bin/python maze_game.py w     # step → (1.5, 3.5)
# → read maze_view.png             wall to the south, turn east

venv/bin/python maze_game.py a     # turn left → East ►
venv/bin/python maze_game.py w     # step → (2.5, 3.5)
venv/bin/python maze_game.py w     # step → (3.5, 3.5)
# → read maze_view.png             wall to the east, turn south

venv/bin/python maze_game.py d     # turn right → South ▼
venv/bin/python maze_game.py w     # step → (3.5, 4.5)
# → read maze_view.png             exit one step to the east

venv/bin/python maze_game.py a     # turn left → East ►
venv/bin/python maze_game.py w     # step → (4.5, 4.5)  🎉 EXIT!
# → read maze_view.png             win banner appears
```

</details>

---

## Tips

- **Always `read maze_view.png` after every move** — never navigate blind
- If the first-person view is a solid wall, you need to turn — use `a` or `d`
- If you see a tall thin wall far ahead, there is open space — walk forward with `w`
- The **cyan dot + line** on the minimap is the most reliable navigation aid
- `look` re-renders the image without spending a move — useful after `init`
- State is stored in `maze_state.json` — do not delete it mid-game
- The game auto-detects **iTerm2** and **Kitty** and will display the image inline in the terminal automatically

---

## Win Condition

Reach cell `(4, 4)` — the green `[E]` square on the minimap.
A green banner `★ YOU FOUND THE EXIT! ★` appears across the 3D view.

**Can you beat 10 moves?** 🏆
