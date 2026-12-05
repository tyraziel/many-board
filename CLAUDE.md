# Many Board — Project Context

Backyard sports scoreboard. FastAPI + SQLite backend, vanilla HTML/JS frontend.
Designed to run on a local network (Raspberry Pi or similar) and be viewed on
phones/tablets at the field.

See **[ADDING_A_SPORT.md](./ADDING_A_SPORT.md)** for the step-by-step guide to
implementing a new sport, and **[AIA_ATTRIBUTION.md](./AIA_ATTRIBUTION.md)**
for the AI-attribution policy referenced in Git Conventions below.

---

## Stack

| Layer | Tech |
|-------|------|
| Backend | Python 3.13+, FastAPI, SQLModel (SQLite), Pydantic v2 |
| Package mgr | uv |
| Lint / format | ruff |
| Type check | mypy |
| Tests | pytest |
| Frontend | Vanilla HTML + CSS + JS (no build step, no frameworks) |

---

## Dev Setup

```bash
# Install dependencies
uv sync

# Run dev server (hot-reload, timestamps in access log)
uv run uvicorn manyboard.main:app --reload --log-config log_config.json

# Run tests
uv run pytest

# Lint + format
uv run ruff check --fix
uv run ruff format

# Type check
uv run mypy src/ scripts/
```

The SQLite database file (`manyboard.db`) is created automatically on first run.
**If you add columns to a model, delete the db file and restart** — SQLite does
not auto-migrate.

---

## Project Structure

```
src/manyboard/
  main.py                   # FastAPI app, router registration
  database.py               # SQLite engine + get_session() dependency
  models/
    football.py             # FootballGame, FootballGameCreate, FootballGameRead
    baseball.py             # BaseballGame, BaseballGameCreate, BaseballGameRead
    generic.py              # GenericGame, GenericGameCreate, GenericGameRead
    pighorse.py             # PigHorseGame, PigHorseGameCreate, PigHorseGameRead, Player
  routers/
    football.py             # All /api/football/games/* endpoints
    baseball.py             # All /api/baseball/games/* endpoints
    generic.py              # All /api/generic/games/* endpoints
    pighorse.py             # All /api/pighorse/games/* endpoints
  static/
    index.html              # Game list / lobby (polls every 1s)
    football.html           # Live football scoreboard (polls every 200ms)
    baseball.html           # Live baseball scoreboard (polls every 200ms)
    generic.html            # Live Generic Game board (polls every 200ms)
    pighorse.html           # Live PIG/HORSE board (polls every 200ms)
    favicon.svg             # SVG favicon (served as /favicon.svg)

scripts/
  session_timing.py         # Generates SESSION_LOG.md's per-turn table — see Session Logging

tests/
  test_api/
    test_football.py
    test_baseball.py
    test_generic.py
    test_pighorse.py
```

---

## Architecture Decisions

### Server is the clock source of truth
Game clocks and play clocks are stored server-side as remaining seconds
(`game_clock`, `play_clock`) plus a `*_started_at` UTC timestamp. On every GET
request the server computes elapsed time and returns the current remaining
seconds. Clients do **not** interpolate between polls — they display exactly
what the server returns. At 200ms polling, max visual lag is imperceptible.

No client-side local clock variables. No competing timers. The pattern that was
removed: `localGameClock` / `localPlayClock` decremented every 1s by a separate
`setInterval`. Do not re-introduce this.

### REST polling, not WebSockets
200ms polling on game views, 1s on the index page. Simple to reason about,
trivially restartable, no connection state to manage.

### Connection status
`failCount` tracks consecutive poll failures. After 3 failures (~600ms) the
header shows a red "Signal Lost" badge. On next success it returns to green
"Connected". Both `football.html` and `baseball.html` implement this.

### Scores stored as JSON strings
Football: `half_scores_json` — `{"away": [null, null, null], "home": [null, null, null]}`
for [1H, 2H, OT]. Columns are nullable; null = not yet played.

Baseball: `scores_json` — `{"away": [...], "home": [...]}` where each cell is
`int` (runs), `null` (inning not yet played), or `"-"` (dash — e.g. home team
wins in top of 9th, bottom never played). The `_cell_runs()` helper handles
all three.

### OT is opt-in
Football OT is hidden by default. The "Enable OT" button in the Control view
sets `ot_enabled = True`. The OT column in the box score and the OT half button
only appear when `ot_enabled` is true OR when OT scores already exist.

### Inning auto-advance
Baseball: recording a 3rd out calls `_end_half_inning()` which finalizes the
current half (null → 0), resets BSO + bases, and advances to the next half or
next inning.

### Build SHA in the header
`GET /api/version` returns `{"sha": "<8-char commit SHA>"}`, computed once at
startup via `git rev-parse --short=8 HEAD` (falls back to `"unknown"` if that
fails, e.g. not a git checkout). Every page fetches it once on load and shows
it under the "MANY BOARD" brand in the header (`.build-sha` / `#build-sha`) —
a quick visual check that a Pi or other deployment is actually running the
commit you think it is. It does not update live; restart the server after a
`git pull` to pick up the new SHA.

### Expired-clock highlight is themed, not hardcoded
Generic Game's clocks turn `var(--accent)` when a count-down clock hits zero
(`.expired` class, toggled alongside the existing `.running` → `var(--highlight)`
pattern) — the same color already used for the "Signal Lost" connection badge,
so "something needs attention" stays one consistent, per-theme color instead
of a hardcoded universal red that wouldn't fit every theme (e.g. Stadium's
cyan accent). Count-up clocks never get this class; they have no ceiling to
expire against; they just run until stopped.

---

## Model Conventions

- All DB models extend `SQLModel` with `table=True`.
- `*Create` schemas are used for POST request bodies.
- `*Read` schemas are returned by all endpoints — they replace raw JSON fields
  with parsed/computed values (e.g. `scores_json` → `InningScores`, clock
  `started_at` timestamps → computed remaining seconds).
- `_to_read(game)` converts a DB model to a Read schema.
- `_save(game, session)` sets `updated_at`, commits, refreshes, and returns.
- `_get_game(game_id, session)` fetches by PK or raises 404.
- `StrEnum` is used for all enum fields (Python 3.11+, no `values()` needed).
- IDs are UUIDs stored as strings.

---

## API Overview

### Football — `/api/football/games`
| Method | Path | Description |
|--------|------|-------------|
| POST | `/` | Create game |
| GET | `/` | List games |
| GET | `/{id}` | Get game |
| DELETE | `/{id}` | Delete game |
| PATCH | `/{id}/score` | Add/subtract score |
| PATCH | `/{id}/down` | Set down + distance |
| PATCH | `/{id}/possession` | Set possession |
| PATCH | `/{id}/timeout` | Use timeout |
| PATCH | `/{id}/timeout/restore` | Restore timeout |
| PATCH | `/{id}/half` | Set half (first/halftime/second/ot/final) |
| PATCH | `/{id}/no-run-zone` | Toggle NRZ |
| PATCH | `/{id}/game-clock` | Set game clock (seconds) |
| PATCH | `/{id}/game-clock/start` | Start game clock |
| PATCH | `/{id}/game-clock/stop` | Stop game clock |
| PATCH | `/{id}/game-clock/reset` | Reset game clock to default |
| PATCH | `/{id}/play-clock` | Set play clock (seconds) |
| PATCH | `/{id}/play-clock/start` | Start play clock |
| PATCH | `/{id}/play-clock/stop` | Stop play clock |
| PATCH | `/{id}/play-clock/reset` | Reset play clock to default |
| PATCH | `/{id}/play-clock/default` | Change play clock reset duration |
| PATCH | `/{id}/half-score` | Manually correct a half score |
| PATCH | `/{id}/pat` | Set PAT marker (1pt / 2pt / clear) |
| PATCH | `/{id}/ot` | Enable/disable OT |
| PATCH | `/{id}/teams` | Update team names |
| PATCH | `/{id}/status` | Set game status string (default `"active"`) |

Half transition logic: FIRST→HALFTIME snapshots 1H score; SECOND→FINAL or
SECOND→OT snapshots 2H score; OT→FINAL snapshots OT score.

### Baseball — `/api/baseball/games`
| Method | Path | Description |
|--------|------|-------------|
| POST | `/` | Create game |
| GET | `/` | List games |
| GET | `/{id}` | Get game |
| DELETE | `/{id}` | Delete game |
| PATCH | `/{id}/ball` | Record ball (4th = walk, resets count) |
| PATCH | `/{id}/strike` | Record strike (3rd = strikeout, adds out) |
| PATCH | `/{id}/foul` | Record foul (no-op at 2 strikes) |
| PATCH | `/{id}/out` | Record out (resets count; 3rd ends half) |
| PATCH | `/{id}/change-sides` | End current half immediately |
| PATCH | `/{id}/run` | Add/subtract run (`delta` body field, default +1) |
| PATCH | `/{id}/inning-score` | Manually set inning score (int or null→"-") |
| PATCH | `/{id}/bases` | Update base runners |
| PATCH | `/{id}/inning/add` | Add an extra inning |
| PATCH | `/{id}/inning/remove` | Remove last (unplayed) inning |
| PATCH | `/{id}/inning` | Jump to inning + half |
| PATCH | `/{id}/count/reset` | Reset B/S count |
| PATCH | `/{id}/teams` | Update team names |
| PATCH | `/{id}/bso-style` | Set BSO display style (dots/numbers/both) |
| PATCH | `/{id}/status` | Set game status string |
| PATCH | `/{id}/stat` | Increment/decrement a stat (`team`, `stat`, `delta`) |
| PATCH | `/{id}/batting` | Set at-bat / next-up text and visibility |

Stats (`stat` field values): `singles`, `doubles`, `triples`, `hrs`, `strikeouts`, `lob`, `errors`.
`team` is `"home"` or `"away"`. `errors` and `strikeouts` should be posted to the **fielding** team.
`home_hits` / `away_hits` are computed in `_to_read` (sum of 1B+2B+3B+HR) and returned read-only.
`home_errors` / `away_errors` are stored directly and also returned in Read.

`batting` fields: `at_bat` (str), `next_up` (str), `at_bat_visible` (bool), `next_up_visible` (bool).
All optional — only supplied fields are updated. Modern view renders banners when visible and non-empty.

### Generic Game — `/api/generic/games`
A 1v1 scoreboard for whatever game comes up. Only team names and score are
always on; everything else is a toggle the operator can flip at any point
during the game via a `*/config` endpoint — not a one-time choice at creation
the way PIG/HORSE's `word` is.

| Method | Path | Description |
|--------|------|-------------|
| POST | `/` | Create game (`home_team`, `away_team`) |
| GET | `/` | List games |
| GET | `/{id}` | Get game |
| DELETE | `/{id}` | Delete game |
| PATCH | `/{id}/score` | Add/subtract score (`team`, `delta` — e.g. 1/2/3/-1/-2/-3) |
| PATCH | `/{id}/teams` | Update team names |
| PATCH | `/{id}/status` | Set game status string |
| PATCH | `/{id}/clock/config` | Toggle main clock on/off, set direction (`down`/`up`) |
| PATCH | `/{id}/clock` | Set clock to any value (stops it) |
| PATCH | `/{id}/clock/start` \| `/stop` \| `/reset` | Start/stop/reset the clock |
| PATCH | `/{id}/clock/default` | Change the clock's reset value |
| PATCH | `/{id}/shot-clock/config` | Same shape as the main clock, plus `show_on_display` |
| PATCH | `/{id}/shot-clock` | Set to any value — not limited to the quick-set presets |
| PATCH | `/{id}/shot-clock/start` \| `/stop` \| `/reset` \| `/default` | Same as the main clock |
| PATCH | `/{id}/shot-clock/reset-start` | Reset to default and start in one step (e.g. after a rebound) |
| PATCH | `/{id}/periods/config` | Toggle periods on/off, set `num_periods` (1-6), set `display` (`"text"`/`"dots"`) |
| PATCH | `/{id}/period` | Jump directly to any period (operator picks, no auto-advance) |
| PATCH | `/{id}/timeouts/config` | Toggle timeouts on/off, set `per_team` (1-4) — resets both teams' counts |
| PATCH | `/{id}/timeout` | Use one (`team`), floors at 0 |
| PATCH | `/{id}/timeout/restore` | Restore one (`team`), ceilings at `timeouts_per_team` |
| PATCH | `/{id}/counter/config` | Toggle on/off, set a custom `label` (e.g. "Fouls") |
| PATCH | `/{id}/counter` | Add/subtract (`team`, `delta`), floors at 0 |
| PATCH | `/{id}/possession/config` | Toggle the possession indicator on/off |
| PATCH | `/{id}/possession` | Set which side has it (`team`: `"home"`/`"away"`/`null` to clear) |
| PATCH | `/{id}/flag/config` | Toggle on/off, set a custom `label` (e.g. "Bonus") |
| PATCH | `/{id}/flag` | Set one team's flag on/off independently (`team`, `active`) |

A down-counting clock can't be started at zero (floor protection, same as
football); an up-counting one has no such floor — it just runs until stopped.
Neither clock auto-resets when the period changes; the operator resets
manually, same as football's clocks not auto-resetting at half transitions.

`shot_clock_show_on_display` is separate from `shot_clock_enabled`: enabled
means it's tracked and usable at all (Control + its own fullscreen tab);
show_on_display controls whether it also appears embedded in the main
Display view. No equivalent exists for the main clock — only asked for on
the shot clock.

`/shot-clock/reset-start` exists only for the shot clock, same reasoning as
`show_on_display` — it's the one that gets reset mid-possession constantly
(after a rebound, a foul, etc.), where tapping Reset then Start every time is
real friction the main clock doesn't have. Subject to the same down-counting
floor protection as `/shot-clock/start`: rejects with 400 if direction is
`"down"` and `shot_clock_default` is 0.

Control's "Clear" button has no dedicated endpoint — it's just the existing
`PATCH /{id}/shot-clock` (set-to-any-value) called with `{"seconds": 0}`,
which already stops the clock as part of that endpoint's normal behavior.
A count-down clock cleared this way correctly shows the themed expired
highlight for free, since it's the same codepath as any other value.

`periods_display` (`"text"` default, or `"dots"`) mirrors baseball's
`bso_style` convention — a display-style choice, not a feature toggle. Dots
mode reuses the same visual language as the timeout dots (outlined = not
current, filled/accent = current period) with the ordinal label (e.g. "3rd
Quarter") kept as a small caption underneath, so you don't lose that context
in the more compact mode. The two modes live in separate elements with
different placement on Display: text sits above the teams (`#d-period-row`,
small, as it always has); dots render much larger and sit just below the
clock row instead (`#d-period-dots-row`) — they're visually different enough
roles that sharing one element/position wasn't a good fit.

### PIG / HORSE — `/api/pighorse/games`
| Method | Path | Description |
|--------|------|-------------|
| POST | `/` | Create game (`word`, `player_names`) |
| GET | `/` | List games |
| GET | `/{id}` | Get game |
| DELETE | `/{id}` | Delete game |
| PATCH | `/{id}/players/add` | Add a player (`name`, optional — defaults to `"Player N"`) |
| PATCH | `/{id}/players/{player_id}/remove` | Remove a player |
| PATCH | `/{id}/players/{player_id}/name` | Rename a player |
| PATCH | `/{id}/players/{player_id}/letter` | Set one letter on/off (`index`, `active`) |
| PATCH | `/{id}/status` | Set game status string |

No home/away pairing — the roster is an arbitrary, mutable list of standalone
players (add/remove any time, not just at creation), stored as a `players_json`
blob (see Model Conventions' JSON-state note). Not literally limited to PIG or
HORSE: `word` is any space-delimited string (`"P I G"` and `"H O R S E"` are
just the two obvious defaults) — `tokens_for(word)` (`models/pighorse.py`)
splits it on whitespace, and each token becomes one toggleable slot sized to
however many tokens that produces, so a token doesn't even have to be a single
letter (e.g. `"STRIKE1 STRIKE2 STRIKE3"` works as well as `"O U T"`). `word` is
set once at creation and has **no update endpoint** — it's a one-time pick.
Letters are independent toggles, not sequential: the `letter` endpoint can set
any index on or off regardless of the others, so a mis-tap is a one-click fix.
The frontend treats a player with every letter/token active as "out" (dimmed,
strikethrough name) — that's view-only styling, not server-side game-over logic.

### Status field (all sports)
Every game model has a `status: str` field (default `"active"`). The UI
currently uses `"active"` and `"final"`. The field is a free string — any value
is accepted. The frontend reads it to show `FINAL` labels or style the display
accordingly.

---

## Frontend Conventions

- Each game view polls `/api/{sport}/games/{id}` every 200ms.
- `state` is the raw parsed JSON from the last successful poll.
- `render()` is called on every successful poll and after every PATCH action.
- `poll()` tracks `failCount`; `setConnStatus(bool)` updates the header badge.
- `switchView(v)` updates the URL search param `?view=v` so refreshes restore
  the current tab.
- Theme is stored in `localStorage` under key `mbTheme`; a `<select>` in every
  header calls `applyTheme(t)` which sets `data-theme` on `<html>` and syncs
  the select. Four themes: `default` (navy/crimson), `stadium` (black/cyan),
  `field` (dark green/orange), `bright` (warm cream/orange-red — light theme
  for daytime/conference projector use, where a dark theme reads poorly).
- Colors use CSS custom properties (`--bg`, `--panel`, `--accent`, etc.) defined
  in `:root` with overrides for `[data-theme="stadium"]`, `[data-theme="field"]`,
  and `[data-theme="bright"]`.
- Orbitron (Google Fonts) is used for clock and score numbers.
- Sport-semantic colors are hardcoded (not themed): ball blue `#3498db`, strike
  orange `#f39c12`, foul `#e67e22`, connected green `#2ecc71`.
- Display views use `clamp(min, preferred, max)` for font sizes and spacing so
  they scale naturally from phones to tablets without media queries.

### Theme-specific view overrides

Views that have a sport-specific aesthetic (e.g. the baseball Scoreboard tab
which mimics a Fenway-style manual scoreboard) should use CSS vars by default
so they inherit the current theme, and add `[data-theme="field"]`-scoped
overrides for the cases where the theme naturally matches the sport aesthetic:

```css
/* Default: use app theme vars */
.fw-board { background: var(--panel); color: var(--text); }

/* Field theme: override to Fenway green palette */
[data-theme="field"] .fw-board { background: #2d5a1b; color: #f5e6c8; }
```

This keeps the view usable in all themes while looking purpose-built in the
most thematically appropriate one.

### View conventions per sport

Each sport has **display views** (read-only, meant to be shown on a screen at
the field) and **operator views** (interactive, used by people running the
game).

**Football (`football.html`)**
| Tab | Purpose |
|-----|---------|
| Display | Big-score TV scoreboard with clocks, possession, NRZ, PAT |
| Box Score | Half-by-half table with live active-half score, clocks |
| Game Clock | Fullscreen Orbitron game clock |
| Play Clock | Fullscreen Orbitron play clock |
| Control | Scorekeeper: scoring, PAT, down/distance, timeouts, half, clocks with set/reset, half-score correction, OT, team names |
| Ref | Field referee: dual clock cards (start/stop), downs, possession, PAT |

**Baseball (`baseball.html`)**
| Tab | Purpose |
|-----|---------|
| Scoreboard | Manual Fenway-style inning-by-inning scoreboard (display, field-appropriate) |
| Modern | Digital inning-by-inning table with R/H/E columns, BSO indicators, base diamond |
| Ump | Field ump: pitch calls (B/S/Out), score +1/−1, bases, change sides, hit/stat buttons |
| Control | Scorekeeper: score correction, inning nav (add/remove/jump), BSO display style (Modern View), team names, game status |

Baseball index cards link to both `?view=scoreboard` and `?view=modern` plus Ump and Control.

**Generic Game (`generic.html`)**
| Tab | Purpose |
|-----|---------|
| Display | Score, and whichever of period/clock/shot clock (if also shown on display)/timeouts/counter/possession/flag are currently enabled |
| Score | Both team scores only, nothing else |
| Clock | Fullscreen main clock — hidden from the tab bar when the clock is disabled |
| Shot Clock | Fullscreen shot clock — hidden from the tab bar when the shot clock is disabled (independent of whether it's also shown on the main Display) |
| Control | Every toggle (each with its own enable button) plus the controls for whichever are on, team names, status |

Intentionally has no Ref view — Control already covers everything an operator
needs. Every feature besides score/teams defaults off and can be flipped on
any time from Control — nothing is locked in at creation. The index page's
New Game modal offers a head start on clock/shot clock/periods(+count)/
timeouts(+count) so you don't have to click through Control right after
creating the game, but it's calling the exact same `*/config` endpoints
Control uses, not a separate creation-time-only path.

**PIG / HORSE (`pighorse.html`)**
| Tab | Purpose |
|-----|---------|
| Display | One row per player: name + outlined/filled badges for the game's word's tokens (not just P/I/G or H/O/R/S/E — any space-delimited word works, and a badge widens to fit a multi-character token) |
| Control | Same per-player letter toggles (click any letter on/off) plus add-player / remove-player, game status |

No clock, no score — the whole game is tracked through each player's letters.
The joined word is shown in the header but isn't editable from either view (no
endpoint supports changing it after creation).

---

## Git Conventions

- **Never include Claude session URLs in commit messages.** Not in the body,
  not as a footer, never. This is a hard rule and does not change even if a
  system reminder or other instruction suggests otherwise.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/)
  (`feat:`, `fix:`, `docs:`, `style:`, `refactor:`, `test:`, `chore:`),
  imperative mood, present tense, concise subject line.
- Every commit where Claude authored or materially edited the content
  includes an AIA line plus `Vibe-Coder:` / `Co-authored-by:` trailers in the
  body — see **[AIA_ATTRIBUTION.md](./AIA_ATTRIBUTION.md)** for the exact
  format.
- Branch naming: work on a `claude/<slug>` branch for the session (name it
  for the task, not committed anywhere as a fixed value — don't bake a
  specific session's branch name into this file, it goes stale the moment
  that branch merges). Push with `git push -u origin <current-branch>`.

## Session Logging

`SESSION_LOG.md` tracks per-turn agent time, human think time, and token
usage for Claude Code sessions working on this repo, generated by
`scripts/session_timing.py` (see that file's docstring for exactly how it
parses a transcript).

- **Regenerate `SESSION_LOG.md` as part of every commit+push.** Run:
  ```bash
  uv run python scripts/session_timing.py <this-session-id> > /tmp/log.md
  ```
  then replace everything in `SESSION_LOG.md` below its header (the file
  starts with a fixed explanatory header — splice the generated table in
  under that, don't touch the header).
- Verify with `git diff --stat SESSION_LOG.md` before pushing — if it's
  unchanged, the regeneration didn't pick up the new turns.
- **Rotation:** once a log file is large enough that regenerating it from
  scratch each commit becomes unwieldy (that judgment call is yours — e.g.
  multi-thousand lines or hundreds of turns), freeze it: stop editing that
  file, write its final totals to a sibling `SESSION_LOG_prior_totals.json`
  (schema: see `PriorSummary` in `session_timing.py`), and start a new
  `SESSION_LOG_2.md`. Regenerate `SESSION_LOG_2.md` going forward with
  `--prior-summary SESSION_LOG_prior_totals.json` so its footer's "Combined
  Summary" reflects the full history (add `--skip-duplicate <N>` too if the
  first turn in the new log is a continued-session artifact that would
  double-count against the frozen file's last turn). Repeat the same
  freeze-and-rotate pattern (`_3.md`, `_prior_totals_2.json`, …) the next
  time a log file grows unwieldy.
- Frozen log files and their paired `*_prior_totals*.json` are historical —
  never edit them.

## Before Committing

- `uv run ruff check --fix && uv run ruff format && uv run mypy src/`
- `uv run pytest`
- Regenerate `SESSION_LOG.md` (see Session Logging above) and confirm it
  actually changed.
