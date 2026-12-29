# Drawing 3D films with this kit

Blocky people in a rich world: simple bodies, rich surfaces, busy hands. Everything is built by code in Blender, nothing is downloaded. `quick.py` is the fast way (read the text at its top), `kit.py`, `stage.py` and `town.py` are what it is made of.

## Every part
| Part | Do this | With |
|---|---|---|
| Sky | Outside whenever the story allows. Three or more colours from horizon to top, clouds with a light and a dark side | `sky("sunset" / "day" / "night" / "storm")` |
| Light | Warm sun from one side, a weaker coloured one from behind, glowing windows and lamps | `sun` twice, `lamp` |
| Surfaces | Everybody and everything has a material you recognise at phone size. Stitches 9 to 12 per stud, paving stones about 1 stud | `mat("knit" / "denim" / "dots" / "stripes" / "plaid" / "cobble" / "brick" / "shingle" / "planks" / "plaster" / "wood" / "grass" / "frosting" ...)` |
| Hair | 90 to 170 strands with one clear direction. Never boxes. The fringe touches the brows | `hairstyle="swoop" / "spiky" / "long" / "bun" / "thin"` |
| Clothes | Everybody different, and something sticks out: hood, pocket, cuffs, skirt, apron, hat | `shirt=(material, colours)`, `extras=(...)` |
| Faces | Large eyes with a light spot, brows, blush. Change on the word, twice or more per 2 s | `faces.py`, `mood(person, "awe.png")` |
| Set | One giant thing that shows the rule, 5 to 20 people around it, houses on both sides, hills behind | `house`, `tree`, `flags`, `person` in a loop |
| Camera | A different idea per shot: low, from above, over a shoulder, following, pulling back to reveal. Lens 30 for two people and a town | `camera`, then move it with `key` |

## Movement
- Legs follow the ground: `run_pose(dist)`, `dist` = studs covered. Never the clock.
- Stop = lean back past straight, then settle: `key(t, (.75, 0), (.95, -13, "out"), (1.25, 0, "back"))`.
- Body parts start one after the other: eyes and head first, then arms, then body, 0.05 to 0.15 s apart.
- Every bigger move: small move the other way first, overshoot (`"back"`), settle.
- The crowd never moves in step: add `i * .37` to the time of each person.
- Something small always moves: flames, flags, steam, snow, a bell.
- Change of pose: `blend(A, B, ease(...))` over 0.2 to 0.35 s. A shot lasts 1 to 2 s.

## First frame
Without sound and without captions, somebody who never saw the channel must understand what is odd here.

## Checks
- Look at a sheet of 24 pictures from the video. Two pictures that look the same = one shot too many.
- Hands over faces, props in front of faces, white flames, fringe above the brows, feet off the ground.

## Never
- `random` without a fixed seed, or anything remembered from the last frame.

## What went wrong before
| Mistake | Now |
|---|---|
| Flames in full power turned white, then lemon yellow | `power=1.7` with an orange colour |
| Stitches and stones far too large | See Surfaces |
| Little cake hid grandpa's face | Carry at the belly: arms forward 44 |
| Hair started behind the forehead | Front strands from `d.z` .40, ending near the brows |
| Crowd hidden behind the two in front | Place them left and right, at x 5 to 7.5 |
| Camera inside a wall at the start of a shot | In the house keep the camera between y -10.4 and 10, in the class -12 and 12 |
| A thing handed from one person to another vanished | Always `P("x").held(...)` or `.on(...)` after the poses, never set a parent by hand |
| Two flat things at the same depth flickered black | 0.05 or more apart, also walls that overlap |
| Phone or hand in front of the face | Turn the person 35 degrees away from the raised arm; hands at 58 to 66 degrees, not 100 |
| A lamp blocked its own light | Light source outside of the lamp housing |
| Letters on houses too thin to read | `Sign(...)`: fat font with a rim, above people's heads, camera high |
| Somebody fell over but stood upright | `pose(rx=-84)` tips the whole body over its feet: minus = on the back, plus = on the face. The head lands 5 x size away from the feet: aim the camera at the middle of the body |
| Candle or phone in a raised hand was upside down | arm up by `ra=(96, …)` means `held(..., (96, 0, 0))`, same sign |
| Phone at the ear hid the face | `P("phone").on(a, "head", (.78, -.12, -.04), (0, 0, 82))`, arm `la=(128, -8)` |
| Dog filled the whole picture | its nose is 2.5 in front of its body: measure the distance from the nose |
| People behind a cake or a table were hidden | lift them (z 1.2 to 2), camera a little higher |
| Speech bubble cut off at the top | Look point halfway between head and bubble, camera 2 further back |
| Rain in front of the camera: drops as big as people | Rain and snow only between the people and the wall behind them |
| Hand in front of the face in "thinking" poses | the arm next to the camera stays down, `ra=(60, -30)` at most |
| Crying man lifted both hands over his face | arms at 70 degrees at most when the face has to be read |
| One snowflake as big as a face | `show()` now leaves out flakes and raindrops nearer than 4.5 to the camera; nothing to do |
