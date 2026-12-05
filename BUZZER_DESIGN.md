# Buzzer / Horn Design (Generic Game)

Design for an audible horn when Generic Game's main clock or shot clock
expires. This document is the agreed design — not yet implemented. Written
up before building so the whole mechanism can be reviewed in one place first.

Scope: Generic Game only. Football/baseball/PIG-HORSE are untouched.

---

## 1. What counts as "expired"

Both clocks — main and shot — use the same rule, per their own direction:

| Direction | Expires when |
|-----------|--------------|
| `"down"` | value reaches `0` |
| `"up"` | value reaches `*_default` |

`*_default` already exists (`clock_default` / `shot_clock_default`) and
already means "the configured duration for this clock" — it's just been
one-sided so far (the value a down-counting clock resets *to*). Count-up
uses the same field as the value it counts *up to*. No new field needed;
this keeps the two directions symmetric instead of inventing a second
"max" concept that duplicates it.

**New behavior this implies:** count-up clocks currently have no ceiling at
all — they run until manually stopped. This design adds one: an up-counting
clock auto-stops at `*_default`, the same way a down-counting clock already
auto-stops at `0`. That auto-stop logic already exists for count-down
(inside `get_game`); it gets a symmetric branch for count-up.

**Only the *automatic* transition counts.** If an operator manually types a
value into Set/Reset/Clear that happens to land on the expiry value (e.g.
clearing the shot clock to `0:00`), that must **not** sound the horn — only
a clock that was actually running and crossed the line on its own does. This
matters in practice: "Clear" was built specifically so an operator can blank
the shot clock to `0:00` without ceremony, and it would be an annoying false
alarm if that silently triggered a 2-second horn every time.

---

## 2. Server-side mechanism

### Stored fields (new, per clock)

```python
clock_expired_at: datetime | None = Field(default=None)
shot_clock_expired_at: datetime | None = Field(default=None)
```

Same treatment as `clock_started_at` today: stored, never exposed directly
in `GenericGameRead` — only a computed boolean derived from it is.

### When `*_expired_at` gets set

Only inside the existing "is this clock still running, and did it just hit
its limit" check in `get_game` (the same block that already auto-stops a
down-counting clock at `0`) — i.e. only when a *running* clock is observed,
server-side, to have just crossed its own limit. Set once, to "now," the
instant that's detected. Also stops the clock at that moment (as it already
does for count-down; count-up gains the same stop).

### When `*_expired_at` gets cleared

Any explicit mutation of that clock clears it, since the "it just expired"
condition no longer applies once something's been done about it:

- `/clock` or `/shot-clock` (set to any value — includes "Clear")
- `/clock/reset`, `/shot-clock/reset`, `/shot-clock/reset-start`
- `/clock/start`, `/shot-clock/start` (starting a fresh run)
- `/clock/config` or `/shot-clock/config` (direction change, or the feature
  getting disabled)

This is what guarantees Clear/Set/Reset never sound the horn themselves —
they always null the timestamp out instead of leaving it for the next poll
to interpret as "just expired."

### Computed Read field

```python
HORN_DURATION_SECONDS = 2

def _horn_active(expired_at: datetime | None) -> bool:
    if expired_at is None:
        return False
    return (_now() - expired_at).total_seconds() < HORN_DURATION_SECONDS
```

Exposed in `GenericGameRead` as `clock_horn_active: bool` and
`shot_clock_horn_active: bool` — computed fresh on every `GET`, same as
`clock` / `shot_clock` themselves already are. No new polling cadence, no
new endpoint: this rides the existing 200ms poll entirely.

---

## 3. Client-side mechanism

The client's whole job is: mirror `*_horn_active`. No local memory of past
polls, no "have I handled this one already" bookkeeping — consistent with
how the app already treats clock values (server computes, client renders,
full stop).

```js
function syncHorn(key, active) {
  if (active && !hornState[key].playing) {
    hornState[key].playing = true;
    startTone(key);
    clearTimeout(hornState[key].failsafe);
    hornState[key].failsafe = setTimeout(() => stopHorn(key), HORN_DURATION_MS);
  } else if (!active && hornState[key].playing) {
    stopHorn(key);
  }
}

function stopHorn(key) {
  hornState[key].playing = false;
  clearTimeout(hornState[key].failsafe);
  // ... actually silence the oscillator/gain node for `key`
}
```

Called once per poll for `'clock'` and `'shot-clock'` with their respective
`*_horn_active` values.

**Failsafe timer:** starting the tone also arms a local timeout matching
`HORN_DURATION_SECONDS`. Whichever happens first — the next poll reporting
`horn_active: false`, or that timer firing — stops the tone. `stopHorn` is
idempotent (safe to call when already stopped). This exists for exactly one
reason: if polling drops out mid-horn (the same condition that already
drives the "Signal Lost" badge), nothing guarantees the client ever sees the
follow-up `false`. Without the timer, a lost connection could leave the horn
sounding indefinitely; with it, 2 seconds is the hard ceiling no matter what
the network does.

**Tone generation:** Web Audio API, a synthesized oscillator (no audio
asset file to add to the repo — consistent with the project having no
build step and no binary assets today). Both clocks share the same tone and
logic for now; easy to differentiate later (e.g. a longer horn for the main
clock vs. a shorter buzz for the shot clock, matching real scoreboards) but
not built that way yet.

**Autoplay caveat:** browsers block audio before any user interaction with
the page. A Display view sitting untouched on a screen at the field may
never get that interaction, so the very first horn could silently fail to
play. Likely needs a one-time "tap to enable sound" affordance on load —
exact UX for that is still open (see below).

---

## 4. Open questions (not yet decided)

1. **Which view(s) actually produce sound** — Display, Control, or both?
   Leaning Display (it's the one meant to represent the live board at the
   field), but this hasn't been confirmed yet.
2. **The "tap to enable sound" affordance** — what it looks like, and
   whether it's a one-time dismissible banner, a button, or something else.
3. Whether the two horns (main clock vs. shot clock) should sound
   different from each other now or later.

---

## 5. Summary of what changes, once built

- `GenericGame` model: + `clock_expired_at`, `shot_clock_expired_at` (stored,
  not exposed).
- `GenericGameRead`: + `clock_horn_active`, `shot_clock_horn_active`
  (computed, read-only).
- `get_game`'s existing auto-stop-at-zero block gains a symmetric
  auto-stop-at-`*_default` branch for count-up, and sets `*_expired_at` in
  both branches.
- Every existing clock-mutation endpoint (`/clock`, `/clock/reset`,
  `/clock/start`, `/clock/config`, and the shot-clock equivalents including
  `/shot-clock/reset-start`) additionally clears the relevant
  `*_expired_at`.
- No new endpoints.
- Frontend: a small horn module (`syncHorn`/`stopHorn`/tone synthesis) called
  once per poll per clock; no new network traffic, no new polling.
