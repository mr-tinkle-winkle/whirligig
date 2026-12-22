# Handoff

State as of 2026-12-22: 0.4.0. Added random themes and a theme per wheel. Everything in the README is built and tested. The Nix package and module have
been evaluated but not built, and the app has only run offscreen: real display, sound and frame pacing are unconfirmed.

## Map

| File | What |
|---|---|
| `whirligig/engine.py` | the physics and the odds. No Qt. Its docstring explains why the odds are right |
| `whirligig/parse.py` | pasted text to entries |
| `whirligig/store.py` | wheels, history and settings in one JSON file |
| `whirligig/commands.py` | runs an entry's command, detached, and reports early failures |
| `whirligig/mixer.py` | sound process: mixes into one `pw-play` stream (shared with Saltus) |
| `whirligig/gui/wheelview.py` | the wheel widget: frame loop, flicking, drawing order |
| `whirligig/gui/themes.py` | `Theme`, the base class: every hook a theme can override. Draws Plain |
| `whirligig/gui/looks.py` | the ten themes |
| `whirligig/gui/paint.py` | small drawing layer over QPainter |
| `whirligig/gui/parts.py`, `dialogs.py`, `app.py` | widgets, dialogs, window |
| `whirligig/qt_ui_kit/` | vendored widget kit; read its `UI_THEMING_GUIDE.md` before UI work |
| `tools/` | makes the sounds and the fixed-weight fonts |

**Adding a theme:** subclass `Theme` in `looks.py`, add it to `LOOKS`, add its sounds to `tools/make_sounds.py` and run it.
The GUI tests cover every theme automatically: layout at the smallest window, contrast, fonts, neighbouring colours, sounds.

## Decisions

- **Slice size is the only weighting.** Hidden odds would need the spin to be steered to a chosen result.
- **Pegs are evenly spaced, not one per slice edge.** The wheel is equally likely to stop in any gap between pegs, so even
  gaps are what makes weights exact. When weights don't divide into 36 pegs or fewer, 30 pegs are used and turned by a random
  part of a gap at launch.
- **Drag varies per spin** (`Wheel.launch`). Without it, spins from one position favoured some slices by up to 40%, since
  drag narrows the range of distances. With it, 6,000 spins from one position stayed within about 8% of fair in a browser
  prototype of the same model.
- **Entries never change under a moving wheel.** Edits wait for the spin to end.
- **`off` and `out` are separate.** `off` is the checkbox; `out` means removed by winning. "Put everyone back" clears only
  `out`. Ticking an entry clears both.
- **Inside wheels live in their entry** (`entry["sub"]`). `Store.trail` is the way down to the current one; `Store.top` is the
  saved wheel it's in. One left with no entries and no history is dropped as a stray click.
- **Click timing.** `Wheel.hits` holds the exact time each peg reached the marker. The mixer places each click inside the frame,
  and a free wheel is drawn `sound_delay` (45 ms by default, in Settings) behind the simulation so both arrive together. 45 ms
  is an estimate from buffer sizes, not a measurement.
- **Hidden marker means different physics.** The wheel coasts without pegs and the top wins, since a result decided by
  an invisible bent marker would look wrong. It clicks from slice to slice.
- **Commands drop `/nix/store` entries from Qt's path variables,** which the Nix wrapper adds and which can crash other Qt apps.
- **Which theme shows** is decided in one place, `Store.look()`: the wheel's own, else its parent's, else this run's random one,
  else the usual one. A wheel's own theme wins over random.
- **No Qt audio.** It has been silent on NixOS where `pw-play` works.
- **System 1 and Pocket LCD** are drawn small, reduced to 2 or 4 colours by Qt, then enlarged without smoothing.
- Playfair Display's licence reserves its name, so the fixed-weight copy is called Maison Display.
- The Nix build runs `tests/test_core.py` only; the GUI tests depend on timing.

## Not done

- Light and dark versions of themes.
- Sharing or exporting a wheel, other than by copying the JSON file.
