# Whirligig

A spin-the-wheel app for NixOS where the wheel is actually simulated. Every peg pushes a springy marker aside, the marker
pushes back, and the last peg can stop the wheel or throw it into reverse. The result is whichever slice the marker's tip
ends up over; nothing is chosen beforehand.

![The default theme](docs/window.png)

## Features

- Weights from 1 to 99. Heavier entries get wider slices, with the exact chance shown beside each.
- Flick the wheel by hand, press the button, or press Space.
- A checkbox on every entry takes it off the wheel without deleting it.
- Wheels inside entries. The wheel button on an entry puts one there or opens it; so does clicking the entry's underlined
  name on the wheel. They nest to any depth.
- A command for any entry (the arrow on its row), run in the shell when it wins. `$WHIRLIGIG_ENTRY` and `$WHIRLIGIG_WHEEL`
  hold the names.
- The marker can be dragged anywhere round the rim, in steps of 15 degrees or freely with Shift, or hidden with the pegs.
- A random theme on each start, from the themes ticked for it, and a theme of its own for any wheel, including those inside
  entries.
- Saved wheels, each with its own entries and history.
- Paste a list: one entry per line, with `x3` (or `, 3`) for a weight.
- Optional removal of each winner until one is left.
- Sounds for every theme: a click per peg and a tune for the winner. Each can be switched off.
- Ten themes with their own wheel, marker, wording and sounds, plus a plain one. "Simplified text" in the theme picker swaps
  themed wording for simple words.

![Themes](docs/themes.png)

Garden Whirligig (default), Game Show, System 1, Roulette, Hi-Fi, Clockwork, Late Edition, Pocket LCD, Pizzeria,
Rose Window, Plain.

## Flake

```nix
inputs.whirligig = {
  url = "github:mr-tinkle-winkle/whirligig";
  inputs.nixpkgs.follows = "nixpkgs";
};

# modules
inputs.whirligig.nixosModules.default
{ services.whirligig = { enable = true; user = "alice"; }; }    # without user: installed for everyone
```

## Keys

| Key | Does |
|---|---|
| Space | Spin |
| Ctrl+V | Paste a list |
| Ctrl+Z | Undo removing or pasting entries |
| Ctrl+N | New wheel |
| Esc, Alt+Left | Back out of a wheel inside another |
| F11 | Full screen |

Wheels are kept in `~/.local/share/whirligig/whirligig.json`.

Fonts are under the SIL Open Font License; see `whirligig/fonts`.
