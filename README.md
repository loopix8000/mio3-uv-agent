# mio3-uv-agent

**English** · [한국어](README.ko.md)

The UV tools of the [Mio3 UV](https://github.com/mio3io/mio3_uv) add-on, usable by an AI agent or a script. No add-on to install, no Blender window, no Python packages.

## What it does

- **41 tools from Mio3 UV 2.2.0**: unwrap in place, straighten, gridify, orient to the world, sort, body parts, symmetrize, stack, align seams, texel density and more.
- **10 tools added here**: seams drawn along paths and rings, automatic opening of tubes, relaxing that keeps both sides of a cut level and clears small overlaps, packing into an exact mirror image, and others.
- **Checks and pictures**: overlaps, folds, gaps, stretch, pixel density, seam alignment and symmetry as numbers, and one image with the UV sheet beside the model, so an agent can judge its own work.

## Start

You need [Blender](https://www.blender.org/) 5.0 or later (tested on 5.3.1, Windows) and Python 3.9 or later.

### Claude Code

```sh
git clone https://github.com/loopix8000/mio3-uv-agent.git "$HOME/.claude/skills/mio3-uv-agent"
```

### Codex

```sh
git clone https://github.com/loopix8000/mio3-uv-agent.git "$HOME/.agents/skills/mio3-uv-agent"
```

For one project only, clone into `.agents/skills/mio3-uv-agent` inside that project. Codex finds new skills by itself; restart it if this one does not show up. Codex can also install it for you:

```text
$skill-installer Install loopix8000/mio3-uv-agent from GitHub with path "." and name "mio3-uv-agent".
```

### Use and update

The commands work in PowerShell, bash and zsh. Then ask for what you need: *"Unwrap body.blend for a 4096 texture, symmetric, seams on the inside of the legs."* In Codex, `$mio3-uv-agent` in the prompt picks the skill by name. To update a clone, run `git pull` in its folder.

### From the command line

```sh
python scripts/uv.py model.blend --islands --check --preview look.png
python scripts/uv.py model.blend --recipe recipes/tidy.json --save model_uv.blend --check --preview after.png
```

`.blend`, `.fbx`, `.obj`, `.glb`, `.ply` and `.stl` can be read. The input file is never overwritten unless you add `--in-place`. If Blender is not found, set `BLENDER_BIN`.

### Try the example

```sh
blender -b --factory-startup --python examples/figure.py -- figure.blend
python scripts/uv.py figure.blend --recipe recipes/figure.json --check --preview figure.png
```

## What it changes

The same body from the same seams, no UVs at the start, laid out three times by this repository alone.

![UV sheets and a leg with stripes: Blender only, turned upright, whole skill](docs/with-and-without.png)

| 4096 texture | Blender only | Turned upright | Whole skill |
|---|---:|---:|---:|
| Seam offset, leg (mean / max) | 213 / 369 px | 8 / 45 px | **0 px** |
| Seam offset, arm (mean / max) | 10 / 20 px | 2 / 6 px | **0 px** |
| Overlapping pixels | 40 | 88 | **0** |
| Exact mirror image, fingers and toes in order | no | yes | yes |
| Angle stretch (1.000 is none) | 1.024 | 1.024 | 1.057 |

*Seam offset* is how far apart the two sides of the cut sit in the texture, as the island lies on the sheet. Most of it is tilt, so turning (Mio3 UV's Orient World) does most of the work. `relax_seam`, written for this project, removes the rest and the overlaps. It costs a little angle stretch and evens out the pixel density in return.

The body is not part of this repository. To repeat the measurement on the mannequin that is:

```sh
python examples/stages.py figure.blend recipes/figure.json
```

| Mannequin, 4096 | Blender only | Turned upright | Whole recipe |
|---|---:|---:|---:|
| Seam offset, leg (mean / max) | 143 / 212 px | 1.6 / 5.2 px | **0 px** |
| Seam offset, back (mean / max) | 333 / 479 px | 34 / 231 px | **0 px** |
| Pixel density, 5% to 95% of the surface | 82 to 117% | 82 to 117% | 90 to 109% |
| Angle stretch | 1.034 | 1.034 | 1.054 |

## Same result as the add-on

Every ported tool was run next to the original on the same mesh and selection, and compared corner by corner.

<!-- parity -->
| | |
|---|---:|
| Tools compared | 41 of 41 |
| Cases (tool, options, mesh) | 294 |
| Same result | **291** |
| Different, and the original also differs between its own runs | 3 |
| Different otherwise | 0 |
| Largest UV difference where counted as the same | 1e-06 |

The 3 open cases place islands that tie, such as a left and a right leg at the same height; the original picks an order by chance, the port always picks the same one. On the uneven test mesh, where nothing ties, all of them match. Per tool: [docs/parity.md](docs/parity.md).
<!-- /parity -->

Reproduce it with your own copy of the add-on: `blender -b --factory-startup --python tests/parity.py -- path/to/mio3_uv`

Not included, because they only draw in the window: checker map, padding preview, UV Mesh, automatic selection sync.

## Documentation

[SKILL.md](SKILL.md) how an agent works with it · [Where to cut](references/seams.md) · [Tools](references/tools.md) · [Selecting](references/selection.md) · [Python](references/python.md) · [Recipes](recipes)

## Licence and credit

GPL-3.0-or-later, see [LICENSE](LICENSE). The ported tools are the work of [Mio](https://github.com/mio3io), Copyright 2025; what was changed is listed in [NOTICE.md](NOTICE.md). If you edit UVs by hand in Blender, use the [original add-on](https://extensions.blender.org/add-ons/mio3-uv/). This is an unofficial port, not made or endorsed by its author.

Models, UVs and textures you make with it are yours; the licence covers only the code.
