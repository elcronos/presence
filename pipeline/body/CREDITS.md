# Body asset: sources and licences

All third-party input is CC0 1.0 (public domain dedication). No attribution is required; it is given anyway.

| Used for | Source | Licence |
|---|---|---|
| Base mesh, macro targets, fingernail mask | MakeHuman / MPFB2 asset data: `3dobjs/base.obj`, `targets/`, `textures/mpfb_fingernails.jpg` (Data Collection AB, Joel Palmius, Jonas Hauquier) | CC0 (MPFB `LICENSE.md` section C) |
| Skeleton layout, starting skin weights | MPFB2 `rigs/standard/rig.game_engine.json`, `weights.game_engine.json` | CC0 |
| Skin colour base, hair, eyebrows | MakeHuman system assets: `young_caucasian_male2`, `short02`, `eyebrow001` | CC0 |
| Shirt fabric | Poly Haven `rough_linen` | CC0 |
| Trouser fabric | Poly Haven `terlenka` | CC0 |
| Watch strap leather | Poly Haven `brown_leather` | CC0 |

Made for this project, in this directory: hand subdivision, UVs, skin relief and colour maps, nails, arm hair,
hand weights, watch and dial (unbranded), garments and tailoring, cloth solver (`native.c`), corrective morphs.

MPFB program code is GPLv3 and MakeHuman's is AGPLv3; none of either was copied or run, only the asset data was read.
Three hair-colour variant files under MakeHuman's `short02` still carry an AGPL notice. They are not used.
The MakeHuman suit and shoes were not used.
Blender 5.3.1 (GPL) was used as a tool for remeshing, unwrapping and review renders; that does not affect the output's licence.
