VEILBOUND v12.11 — CITY ARCHITECTURE AUDIT
=========================================

Structure: five variants, each 192 x 72 x 192 blocks.
Each variant: 4 districts, 28 buildings, 12 POIs and 41 real loot chests.
Total: 140 buildings, 60 POIs and 205 loot chests across all five templates.

ROOF FAMILY COUNTS (140 BUILDINGS)
---------------------------------
Gable roofs with continuous stepped roof skin: 38
Mansard / parapet with 3x3 roof access hut: 40
Industrial roofs with inset clerestory skylights: 25
Filled stepped dome roofs: 26
Roof gardens with complete deck and continuous parapet: 11

GENERATION AND SUPPORT CHECKS
------------------------------
Variant | rails | rods | lights | chains | support columns | fire escape steps | total
1       | 772   | 11   | 71     | 2      | 558              | 58                 | 1,472
2       | 731   | 10   | 61     | 3      | 468              | 49                 | 1,322
3       | 785   | 11   | 60     | 3      | 629              | 60                 | 1,548
4       | 697   | 13   | 61     | 3      | 415              | 41                 | 1,230
5       | 773   | 10   | 65     | 2      | 646              | 64                 | 1,560
TOTAL   | 3,758 | 55   | 318    | 13     | 2,716            | 272                | 7,132

FIXES FROM USER'S IN-GAME SCREENSHOTS
-------------------------------------
- Gable roof: replaced the two exposed side rails with a continuous block roof skin.
- Gable ends: both triangular faces are filled and checked in the written NBT.
- Industrial roof: old sawtooth/overhanging brick rails are replaced by a sealed roof with recessed skylight strips.
- Flat/mansard roof: no thin 1x1 rooftop tower; compact capped 3x3 access hut and continuous parapet.
- Shop canopies: solid beam/slab with support posts, no spaced floating strips.
- Bay windows: supporting piers continue to local ground height.
- Rubble: each placed cluster block uses its own height-map cell.
- Chest placement: collision-safe search and hard failure if exactly 41 real chests cannot be placed.

LIMITS
------
All counts and continuity checks are static checks on generator data and NBT. They cannot prove the final visual quality, player collision, pathfinding, lighting, or chunk-edge behavior. In-game verification is still required.