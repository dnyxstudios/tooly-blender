# Tooly for Blender — changelog

## 0.17.0 — Layers card: highlight keys, then ease them
- Drag a box in the Layers timeline to select keys (Shift adds). Click a key = just that key, Shift-click adds / removes.
- The card's selection is Blender's real key selection, so it shows in the Timeline / Dope Sheet too, and keys you select there light up yellow in the card.
- Ctrl+E over the Layers card opens the Tooly wheel: pick a curve and it goes on the selected keys only (just the properties you selected, e.g. Position and not Scale). The Graph card's APPLY does the same.
- Safety: dragging and X / Delete only touch selected keys on rows you can see (twirled open), never keys Blender left selected elsewhere.

## 0.16.0 — Layers card (AE-style timeline) + Shift+A / D
- Ctrl+Shift+E > Layers (press L): every object is a layer row with an AE label colour (mesh aqua, camera pink, light yellow, null red) and a layer bar. Where Tooly Hide hides it, the bar has a gap.
- Twirl a layer open (triangle, or U for the selected / all animated layers): Position, Rotation, Scale + everything else it animates, with value, stopwatch, and AE key shapes (bowtie = ease, diamond = linear, square = hold).
- Click a key to select (Shift adds), drag to move it in time (landing on a key replaces it, like AE), X / Delete removes. Drag a layer bar to slide the whole layer's animation. Click a layer name to select the object.
- Click or drag the ruler to scrub. Work area shows on the ruler. Filters: Animated, Selected, Mesh, Camera, Light, Null, Other (several at once). Scroll with the wheel / trackpad.
- Shift+A / Shift+D: 10 frames back / forward (Timeline, Dope Sheet, Graph Editor, NLA, Tooly cards). Blender's Shift+D duplicate keys there is replaced (Ctrl+C / Ctrl+V still works).

## 0.15.0 — Stopwatches (AE keyframing)
- Like AE: a property with keys has its stopwatch on. Change it at any frame (move, rotate, scale, type a number, pose a bone) and a key is made there, on that property only. Moving the playhead or editing curves never makes keys.
- Alt+Shift+P / S / R: key Position / Scale / Rotation at the playhead (3D View, Pose mode, Dope Sheet / Timeline, Graph Editor). Turns that stopwatch on.
- 3D View sidebar (N) > Tooly tab > Layer: stopwatch + AE key navigator (< diamond >) for Position, Rotation, Scale, plus every other animated property under "Also animated". Stopwatch off = all its keys deleted (Ctrl+Z brings them back).
- Alt+B clears the work area (same as Blender's Alt+P).

## 0.14.0 — AE keys on the timeline editors
- Over the Timeline, Dope Sheet, Graph Editor, NLA and Tooly cards (not the 3D view):
  - A / D: one frame back / forward. Hold to keep going.
  - B / N: work area start / end at the playhead (Blender's preview range, the orange band; playback loops inside it).
  - Cmd+A: select all keys (A was select all there).
- Bouncy card: typing P S R still presses those keys; A now steps a frame (click the "any" key instead).
- Turn any key off: Preferences > Keymap, search "Tooly".

## 0.13.0 — Speed button + Bouncy card
- Graph card: the Speed button from the Figma dock. Click: a pink speed ghost behind the curve. Right-click: the curve morphs into Tooly's speed graph (peak speed pills like "4.0x"); drag the handles there to set influence + speed, like AE. Right-click again to go back.
- Ctrl+Shift+E now asks which card: Graph or Bouncy (press G or B). On a box it switches the card.
- New Bouncy card: the AE Bouncy panel (same switch and keycaps, pictures made from its SVG + CSS). Switch: Overshoot+ / Bounce Back (drag or click, it springs). Keys: P Position, S Scale, R Rotation, any = everything animated. Press the same key in the same mode again to remove it. Typing P S R A over the card presses the keys too.
- Sliders: Amplitude, Frequency, Decay (double-click = default), Floor (Overshoot+ only). They change the bounce live on selected objects and are remembered (~/Library/Application Support/Tooly/blender-bouncy.json).
- How it works: Blender has no expressions, so the wobble is baked into the Delta Transform channels, in its own action on an NLA track "Tooly Bouncy". Your keys are never touched, the Timeline only shows your keys, and it rebuilds itself when you move keys or change settings. Same maths as AE Bouncy.
- Message pill at the bottom says what happened (AE's words).

## 0.12.2 — fix: Figma toolbar icons, smooth edges
- Toolbar icons are now the SVGs from the Tooly Designs UI Figma file ("Dock Buttons"), at Figma's sizes and places (scaled to the card), with Figma's separator lines.
- No more thick, rough edges: each icon is rendered once at 12x (headless Chrome, from the Figma SVG) and drawn as a smooth picture, 36 samples per pixel, so it stays clean when small, turning or squeezing.
- Fix: the card no longer changes size when you switch between your library and your saved curves.
- Speed button from the Figma dock: not built yet (its spot is left out).

## 0.12.1 — fix: Tooly's real toolbar icons
- The toolbar now draws Tooly's own icon artwork (the SVG paths from the AE panel), at Tooly's sizes, instead of hand-drawn line icons.
- Their states match too: the magnet turns over and goes pink with white tips, the mirror halves swap, the bookmark fills yellow, the heart fills red from the middle, Copy from keys draws a green check. Hover grows them 1.12x, a click squeezes them.

## 0.12.0 — Graph panel, step g2: toolbar, saving, motion, bigger tiles
- Tiles are bigger: 6 to a row (was 8), taller, thicker curve icon.
- Toolbar under the graph, like Tooly's: Undo, Redo | Snap, Mirror | Copy values (right-click: paste), Copy graph from keys | Saved, Heart. Hover a button: its name shows top right.
- Heart saves the curve you made. Bookmark switches the tiles between your Tooly library and your saved curves. Heart again, or right-click a saved tile, removes it. Kept in ~/Library/Application Support/Tooly/blender-graphs.json (Tooly's AE file is never written).
- Snap: handles stick to eighths, guides turn pink. Without snap they still stick to the top and bottom of the frame.
- Motion: card parts rise in one after the other, the curve glides to a new one (0.3 s), handles spring bigger on hover, tiles and APPLY dip when clicked, overshoot zoom is smooth, toasts (Copied, Saved...).
- Not yet: speed graph, naming / colouring saved curves, collections.

## 0.11.0 — Graph panel, step g1: the Graph card in a Tooly Box
- The box (Ctrl+Shift+E over any editor) now shows Tooly's Graph card: same sizes and colours as the AE panel, black DNYX card.
- Drag the pink and blue handles to shape the curve. Pull past the top or bottom and the graph zooms out for overshoot. Values show top right.
- Preview track under the graph runs the curve.
- Tiles: your 12 library curves, with their colours. Click one to load it. The loaded one turns dark.
- APPLY eases the selected keys (same rules as the wheel), one undo step. Green APPLIED, or red SELECT 2+ KEYS.
- Not yet: the toolbar (undo, snap, mirror, copy from keys, values), saving curves.

## 0.10.0 — prototype: Tooly Box (docked panel)
- Ctrl+Shift+E turns the editor under the mouse into a Tooly box: a docked, resizable panel drawn by Tooly. Test content only: a ball to drag, a button that counts clicks.
- The x in its corner turns it back into the editor it was.
- Under the hood it is a Text Editor showing the text "Tooly Box", header hidden. It is saved with the file.

## 0.9.1 — fix: hide keys can be moved
- HID no longer keys "Show in Viewports". Blender deselects an object on frames where that is off, and the Timeline then drops its keys, so they could not be moved.
- HID now keys "Renders" (off in renders) + Delta Scale 0 (gone in the viewport). The object stays selected on hidden frames and its keys stay in the Timeline. Normal scale and scale keys are not touched.
- Running HID on an object that still has 0.9.0 hide keys removes the old "Show in Viewports" channel.

## 0.9.0 — step f7 + f8: Centre in World, Hide From Here
- CTR Centre in world: every selected object goes to world 0, 0, 0, also inside a parent chain or with a position parent. Rotation and scale stay.
- With location keys: all of them shift by the same amount, so the object is at 0, 0, 0 on the current frame and the move keeps its shape.
- HID Hide from here: hidden up to the frame before, visible from the current frame (viewport + render), with two CONSTANT keys. Same tool again on the same frame flips it: visible before, hidden from here.
- All 8 Quick Tools are now built.

## 0.8.0 — steps f5 + f6: Position parent, Centre anchor
- POS Position parent: selected objects follow the active (last clicked) object's position only. A Child Of constraint "Tooly Position Parent" with only Location on and its inverse set, so nothing jumps and no values or keys change. Running it again with another parent re-points the same constraint without a jump.
- ANC Centre anchor: origin to the middle of the bounding box, for meshes, curves and text. The object stays put on every frame: location keys all shift by the same amount, children stay where they are, and other objects sharing the same mesh stay put too. Object mode only.

## 0.7.0 — steps f3 + f4: Add Light, Parent
- LGT Add Light: area light "LGT_<object>_key", up and to the left of the viewport's angle, Track To the aim. Distance 3x and size 1.5x the selection's radius, power 40 W x distance squared, colour #F7FCFF. The new light ends up selected.
- One aim per object: the camera and the light share "AIM_<object>" (the camera tool reuses it too now).
- PAR Parent: selected objects become children of the active (last clicked) one. Nothing moves; the children keep their own values and keys. Errors: "Click the parent last", "Select 2+ objects", "That makes a loop".

## 0.6.0 — step f2: Add Camera
- CAM Add Camera: "CAM_<object>" with a Track To ("Tooly Aim") on a new empty "AIM_<object>" at the centre of the selection (bounding boxes, so several objects work).
- The camera sits along the 3D Viewport's current angle, moved back until the selection fills the frame with a little air (15%). Lens 35 mm.
- It becomes the scene camera only if the scene has none. The new camera ends up selected. The aim is not parented to anything.

## 0.5.0 — steps e + f1: pages, Quick Tools page, Add Null
- 1 = Graph, 2 = Quick Tools while the wheel is open (works while Ctrl+E is held). Balls fly out again from the middle. The wheel always opens on Graph.
- Page pill under the ring ("Graph · 1/2"), like Smoothy's.
- Quick Tools page in Tooly's tools-wheel look: 8 labelled balls, hub shows the code + mouse icon + what a click does. dnyx colours.
- NUL Add Null: one empty per selected object, at the object, named "<object>_NULL", clean (no rotation, scale 1). The object is parented to it without moving and keeps its own values and keys. If it had a parent, the null takes that place in the chain. The new nulls end up selected.
- The other 7 tools answer "Not built yet" (red hub) for now.

## 0.4.0 — step d: curves apply to keys
- Picking a curve now eases the keys (all 12 curves). Keys never move; only the two handles inside each pair change (FREE). Outer handles stay exactly where they were.
- Graph Editor: every pair of neighbouring selected keys on the curves you can see.
- Dope Sheet / Timeline / 3D Viewport: every curve of the selected objects (object, bones, object data, shape keys), between the frames that have a selected key.
- Nothing to ease: red hub "Select 2+ keys" for 1.1 s (AE's words), then it closes.
- One undo step per apply (Cmd+Z). Esc / right-click adds no undo step.
- The wheel is drawn across the whole window, on top of headers and neighbouring editors, so a small editor (the Timeline) no longer cuts it off. It stays inside the editor when that is big enough.

## 0.3.0 — step c: hover, flick, click
- Moving the mouse past 44 px lights the ball in that direction (angle pick, like Smoothy). It pops to 1.16x with a .22s spring; the hub shows that curve and restarts its dot.
- Hold Ctrl+E, flick, let go of E (held > 0.26 s) picks the lit ball.
- Click picks the lit ball; click with nothing lit picks the last curve used.
- For now a pick only shows the curve name in the status bar. The ring moves to the last pick (this session).

## 0.2.0 — step b: Smoothy look (static)
- 12 balls in a ring (R 124), Smoothy's sizes, lips and spring fly-out (16 ms apart).
- Tooly's 'dnyx' colorway: blue balls #7F9CF0, cream #f4f1ea when lit. Tinted curves keep their library colour.
- Curves come live from Tooly's library (graph-presets.json: the wheel collection, else the row), like Smoothy. Built-in copy of the 12 if the file is missing.
- Hub: curve + dashed handles, name in Fredoka, running dot preview.
- Ring on the last-used curve (In Eas for now).

## 0.1.0 — step a: empty wheel
- Installs as a Blender extension (drag the zip in).
- Ctrl+E in the 3D Viewport, Graph Editor and Dope Sheet opens the dark centre hub at the mouse, with Smoothy's spring pop.
- Esc, right-click or Ctrl+E again closes it.
