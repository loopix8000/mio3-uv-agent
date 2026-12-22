# Where to cut

A part lies flat without much stretch when it is one open sheet that is not strongly domed. So: a ring where a limb begins and ends, one cut along each tube, and a dart or an extra border where a dome is left over. Then hide the cuts.

| Part | Cuts that work |
|---|---|
| Torso | Rings at the neck, arm roots and leg roots; one cut down the middle of the back; short cuts over the shoulders. Side seams instead of the back give two separate panels, easy to paint but with two visible seams |
| Arm, sleeve | Ring at shoulder and wrist, one cut underneath |
| Leg, trousers, stocking | Ring at top and ankle, one cut on the inside. Between the legs, keep the cut on the mirror plane |
| Hand | Border around the edge of the hand separates palm and back. Fingers: ring at the root, cut on the palm side |
| Foot, shoe | Sole apart from the top, border along the edge of the sole |
| Head | Face and back of the head apart, the border over the crown and **behind** the ears, or one piece with a cut from nape to crown. A dart under the chin when the jaw is deep. Ears apart, with the ring at their root. Eye and mouth holes stay open; they need no cut |
| Hair strand, belt, ribbon | Cut along the side that faces inward, then `gridify` |
| Box, machine part | `sharp` angle, then `open_tubes` |
| Pipe, bottle | Ring at each end, one cut at the back: `open_tubes` finds it |

## Drawing them

- **`ring`** for limbs. It follows the edge loop. Where no loop closes, for example at an ear or a thumb, it takes the shortest closed way around and says so.
- **`around`** for areas: `{"tool": "mark_seam", "around": {"box": {"y": [0.03, null]}}}` puts a border around everything behind y = 0.03. The border may move by `slack` faces (1) to avoid zigzags; 0 keeps it exactly at the selected faces. Seams that exist already are used where they are near. Mark the ears first, then the back of the head.
- **`path`** for everything else. Between two points it takes the shortest way that likes to go straight on, so add a point where it leaves the line you want. The output lists the vertices it went `through`.

Points are world coordinates and snap to the nearest vertex. Look up candidates with `--near 0.13,0.03,1.55`. On thin parts such as ears, the nearest vertex may be on the wrong side; give the way it should face as three more numbers: `[0.15, 0.05, 1.5, 0, 1, 0]`.

Look at the seams before unwrapping: `--preview seams.png --views front,back,left,bottom` works without UVs and shows them in red.
