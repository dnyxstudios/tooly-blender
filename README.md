# Tooly for Blender

After Effects-style animation tools for Blender: an easing wheel, one-click rigging tools, AE timeline keys, stopwatches, and a layer timeline.

Made for motion designers who know After Effects and want Blender to feel familiar.

![The Tooly wheel: easing curves on one page, Quick Tools on the other](docs/wheel.gif)

## What you get

- **Graph Wheel** (`Ctrl+E`): 12 easing curves in a ring at your mouse. Pick one and it eases the selected keys. Keys never move; only the handles between them change.
- **Quick Tools** (`Ctrl+E`, then `2`): eight one-click tools.

  | Code | Tool | What it does |
  |---|---|---|
  | NUL | Add Null | A clean empty at each selected object, with the object parented to it |
  | CAM | Add Camera | A camera framed on the selection, aimed at a target empty |
  | LGT | Add Light | An area key light aimed at the selection |
  | PAR | Parent | Parent the selection to the last-clicked object, with no jump |
  | POS | Position parent | Follow the last-clicked object's position only |
  | ANC | Centre anchor | Origin to the middle of the object, without moving it |
  | CTR | Centre in world | Move to 0, 0, 0 and keep the animation's shape |
  | HID | Hide from here | Hidden before the current frame, visible from it (run again to flip) |

- **Tooly Box** (`Ctrl+Shift+E` over any editor): a docked panel with three cards.
  - **Graph** (`G`): draw your own curve, preview it, see its speed graph, save favourites, apply to keys.
  - **Bouncy** (`B`): overshoot or bounce after your keys on position, scale or rotation, with amplitude, frequency and decay sliders. Your own keys are never touched.
  - **Layers** (`L`): an AE-style layer timeline. Twirl a layer open to see its properties and keys, drag keys, slide layer bars, box-select keys.
- **Stopwatches**: once a property has keys, changing it at any frame makes a key there, on that property only.
- **AE keys in the timeline editors**: see the shortcut table below.

## Install

Needs **Blender 5.0 or newer**.

1. Download the latest `tooly_blender` zip from the [Releases](../../releases) page.
2. In Blender, go to Edit > Preferences > Get Extensions.
3. Open the dropdown arrow at the top right and choose **Install from Disk**.
4. Pick the zip.

You can also drag the zip into the Blender window.

## Shortcuts

| Keys | Where | What it does |
|---|---|---|
| `Ctrl+E` | 3D Viewport, Graph Editor, Dope Sheet, Timeline | Open the wheel |
| `1` / `2` | While the wheel is open | Graph page / Quick Tools page |
| `Ctrl+Shift+E` | Over any editor | Turn it into a Tooly Box (pick `G`, `B` or `L`) |
| `A` / `D` | Timeline editors | One frame back / forward |
| `Shift+A` / `Shift+D` | Timeline editors | Ten frames back / forward |
| `B` / `N` | Timeline editors | Work area start / end at the playhead |
| `Alt+B` | Timeline editors | Clear the work area |
| `Cmd+A` | Timeline editors | Select all keys |
| `Alt+Shift+P` / `S` / `R` | 3D Viewport, timeline editors | Key Position / Scale / Rotation |

"Timeline editors" means the Timeline, Dope Sheet, Graph Editor, NLA and the Tooly cards.

These replace some of Blender's own keys in those editors (for example `A` for select all and `Shift+D` for duplicate keys). To turn any of them off, go to Preferences > Keymap and search "Tooly".

## Good to know

- **Built and tested on macOS.** It has not been tested on Windows or Linux. Saved curves and Bouncy settings are stored in `~/Library/Application Support/Tooly/`.
- **Works on its own.** If you also use Tooly for After Effects, the wheel shows the curves from your Tooly library; if not, it uses a built-in set of 12.
- **Bouncy bakes its motion** into the object's Delta Transform channels on its own NLA track ("Tooly Bouncy"), because Blender has no expressions. It rebuilds itself when you move keys.
- See [CHANGELOG.md](CHANGELOG.md) for what each version added.

## Licence

The code is free software under the [GNU General Public License v3.0 or later](LICENSE). You can use it, change it and share it, as long as versions you share stay under the same licence.

The Fredoka font in `assets/fonts` is under the SIL Open Font License (see `assets/fonts/OFL-Fredoka.txt`).

"Tooly" and the DNYX Studios name and logo are not covered by the code licence. If you publish a changed version, please give it a different name.

Shared as-is, with no warranty and no promise of support.

© 2026 DNYX Studios
