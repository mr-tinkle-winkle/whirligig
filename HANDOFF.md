# Handoff

State as of 2026-12-22: 0.2.0. Added a checkbox per entry and renamed "Toned-down text" to "Simplified text", which now
covers the title too. Everything in the README is built and tested. The Nix package and module have
been evaluated but not built, and the app has only run offscreen: real display, sound and frame pacing are unconfirmed.

## Map

| File | What |
|---|---|
| `whirligig/engine.py` | the physics and the odds. No Qt. Its docstring explains why the odds are right |
| `whirligig/parse.py` | pasted text to entries |
| `whirligig/store.py` | wheels, history and settings in one JSON file |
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
- **No Qt audio.** It has been silent on NixOS where `pw-play` works.
- **System 1 and Pocket LCD** are drawn small, reduced to 2 or 4 colours by Qt, then enlarged without smoothing.
- Playfair Display's licence reserves its name, so the fixed-weight copy is called Maison Display.
- The Nix build runs `tests/test_core.py` only; the GUI tests depend on timing.

## Not done

- Light and dark versions of themes.
- Sharing or exporting a wheel, other than by copying the JSON file.
