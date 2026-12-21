"""VEILBOUND v12.11 city architecture rebuild generator (Forge 1.20.1).

Builds five 192x72x192 structures with closed gable ends, coherent district palettes,
complete industrial roofs, supported street-level details, stairwells, 12 POIs and 41 chests.
"""
import gzip
import random
import struct
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
ROOT = PROJECT_ROOT / 'src/main/resources'
OUT = ROOT / 'data/veilbound/structures/ruined_city'
OUT.mkdir(parents=True, exist_ok=True)
_SHARED_ROAD_CACHE = None
# The generator works on a 128x128 logical plan and expands each logical tile
# into a seamless 1-or-2 block span on both horizontal axes when writing NBT.
# This preserves doors as working double-leaf openings, keeps chests/jigsaw
# unique, and gives the city a real 192x192 footprint.
W, H, D = 128, 72, 128
OUTPUT_SCALE_NUM = 3
OUTPUT_SCALE_DEN = 2
OUT_W = W * OUTPUT_SCALE_NUM // OUTPUT_SCALE_DEN
OUT_D = D * OUTPUT_SCALE_NUM // OUTPUT_SCALE_DEN
BUILDINGS_PER_DISTRICT = 7
ANCHOR_Y = 10

# NBT tag ids
END, BYTE, SHORT, INT, LONG, FLOAT, DOUBLE, BYTE_ARRAY, STRING, LIST, COMPOUND, INT_ARRAY, LONG_ARRAY = range(13)


def s_utf(value):
    data = value.encode('utf-8')
    return struct.pack('>H', len(data)) + data


def payload(tag_type, value):
    if tag_type == BYTE: return struct.pack('>b', int(value))
    if tag_type == SHORT: return struct.pack('>h', int(value))
    if tag_type == INT: return struct.pack('>i', int(value))
    if tag_type == LONG: return struct.pack('>q', int(value))
    if tag_type == FLOAT: return struct.pack('>f', float(value))
    if tag_type == DOUBLE: return struct.pack('>d', float(value))
    if tag_type == STRING: return s_utf(value)
    if tag_type == LIST:
        element_type, items = value
        return struct.pack('>bi', element_type, len(items)) + b''.join(payload(element_type, item) for item in items)
    if tag_type == COMPOUND:
        result = bytearray()
        for name, child_type, child_value in value:
            result.append(child_type)
            result.extend(s_utf(name))
            result.extend(payload(child_type, child_value))
        result.append(END)
        return bytes(result)
    if tag_type == INT_ARRAY:
        return struct.pack('>i', len(value)) + b''.join(struct.pack('>i', int(x)) for x in value)
    if tag_type == LONG_ARRAY:
        return struct.pack('>i', len(value)) + b''.join(struct.pack('>q', int(x)) for x in value)
    if tag_type == BYTE_ARRAY:
        return struct.pack('>i', len(value)) + bytes(value)
    raise ValueError(f'Unsupported NBT type {tag_type}')


def write_nbt(path, root_compound):
    raw = bytes([COMPOUND]) + s_utf('') + payload(COMPOUND, root_compound)
    with open(path, 'wb') as stream:
        with gzip.GzipFile(fileobj=stream, mode='wb', mtime=0, compresslevel=5) as gz:
            gz.write(raw)


def smooth(t):
    return t * t * (3.0 - 2.0 * t)


def value_noise(seed, x, z, scale):
    gx, gz = x / scale, z / scale
    x0, z0 = int(gx), int(gz)
    tx, tz = smooth(gx - x0), smooth(gz - z0)

    def value(ix, iz):
        n = (seed ^ (ix * 0x9E3779B1) ^ (iz * 0x85EBCA77)) & 0xFFFFFFFF
        n ^= n >> 16
        n = (n * 0x7FEB352D) & 0xFFFFFFFF
        n ^= n >> 15
        n = (n * 0x846CA68B) & 0xFFFFFFFF
        n ^= n >> 16
        return (n / 2147483647.5) - 1.0

    a = value(x0, z0) * (1 - tx) + value(x0 + 1, z0) * tx
    b = value(x0, z0 + 1) * (1 - tx) + value(x0 + 1, z0 + 1) * tx
    return a * (1 - tz) + b * tz


THEMES = [
    {
        'name': 'ashen_gothic', 'ground': 'minecraft:coarse_dirt', 'subsoil': 'minecraft:stone',
        'rock': 'minecraft:cobblestone', 'road': 'minecraft:cracked_stone_bricks',
        'road_alt': 'minecraft:stone_bricks', 'curb': 'minecraft:polished_andesite',
        'pavement': 'minecraft:mossy_stone_bricks', 'plaza': 'minecraft:polished_andesite',
        'wall': 'minecraft:stone_bricks', 'trim': 'minecraft:chiseled_stone_bricks',
        'wood': 'minecraft:dark_oak_planks', 'roof': 'minecraft:deepslate_bricks',
        'accent': 'minecraft:cyan_stained_glass', 'glass': 'minecraft:light_blue_stained_glass',
        'light': 'minecraft:lantern', 'rubble': 'minecraft:cracked_stone_bricks',
        'styles': [
            {'wall':'minecraft:stone_bricks','trim':'minecraft:mossy_stone_bricks','wood':'minecraft:oak_planks','roof':'minecraft:stone_bricks','accent':'minecraft:cyan_stained_glass','glass':'minecraft:light_blue_stained_glass','floor':'minecraft:cracked_stone_bricks','props':['minecraft:bookshelf','minecraft:lectern','minecraft:barrel']},
            {'wall':'minecraft:deepslate_bricks','trim':'minecraft:polished_deepslate','wood':'minecraft:dark_oak_planks','roof':'minecraft:deepslate_tiles','accent':'minecraft:purple_stained_glass','glass':'minecraft:gray_stained_glass','floor':'minecraft:polished_deepslate','props':['minecraft:chiseled_bookshelf','minecraft:lectern','minecraft:chain']},
            {'wall':'minecraft:mossy_cobblestone','trim':'minecraft:stone_bricks','wood':'minecraft:spruce_planks','roof':'minecraft:stone_bricks','accent':'minecraft:green_stained_glass','glass':'minecraft:lime_stained_glass','floor':'minecraft:coarse_dirt','props':['minecraft:barrel','minecraft:composter','minecraft:lantern']},
            {'wall':'minecraft:bricks','trim':'minecraft:cracked_stone_bricks','wood':'minecraft:spruce_planks','roof':'minecraft:bricks','accent':'minecraft:orange_stained_glass','glass':'minecraft:yellow_stained_glass','floor':'minecraft:stone_bricks','props':['minecraft:blast_furnace','minecraft:anvil','minecraft:barrel']},
            {'wall':'minecraft:polished_deepslate','trim':'minecraft:crying_obsidian','wood':'minecraft:dark_oak_planks','roof':'minecraft:polished_blackstone_bricks','accent':'minecraft:amethyst_block','glass':'minecraft:purple_stained_glass','floor':'minecraft:polished_deepslate','props':['minecraft:amethyst_block','minecraft:lectern','minecraft:chain']},
        ],
    },
    {
        'name': 'black_foundry', 'ground': 'minecraft:gravel', 'subsoil': 'minecraft:deepslate',
        'rock': 'minecraft:cobbled_deepslate', 'road': 'minecraft:polished_blackstone_bricks',
        'road_alt': 'minecraft:cracked_deepslate_bricks', 'curb': 'minecraft:polished_blackstone',
        'pavement': 'minecraft:deepslate_bricks', 'plaza': 'minecraft:polished_blackstone',
        'wall': 'minecraft:deepslate_bricks', 'trim': 'minecraft:chiseled_deepslate',
        'wood': 'minecraft:spruce_planks', 'roof': 'minecraft:polished_blackstone_bricks',
        'accent': 'minecraft:orange_stained_glass', 'glass': 'minecraft:gray_stained_glass',
        'light': 'minecraft:soul_lantern', 'rubble': 'minecraft:cobbled_deepslate',
        'styles': [
            {'wall':'minecraft:polished_blackstone_bricks','trim':'minecraft:polished_blackstone','wood':'minecraft:dark_oak_planks','roof':'minecraft:polished_blackstone_bricks','accent':'minecraft:orange_stained_glass','glass':'minecraft:gray_stained_glass','floor':'minecraft:cracked_deepslate_bricks','props':['minecraft:blast_furnace','minecraft:anvil','minecraft:chain']},
            {'wall':'minecraft:deepslate_bricks','trim':'minecraft:chiseled_deepslate','wood':'minecraft:spruce_planks','roof':'minecraft:deepslate_tiles','accent':'minecraft:cyan_stained_glass','glass':'minecraft:light_blue_stained_glass','floor':'minecraft:polished_deepslate','props':['minecraft:barrel','minecraft:smoker','minecraft:iron_bars']},
            {'wall':'minecraft:bricks','trim':'minecraft:cracked_deepslate_bricks','wood':'minecraft:dark_oak_planks','roof':'minecraft:nether_bricks','accent':'minecraft:red_stained_glass','glass':'minecraft:gray_stained_glass','floor':'minecraft:stone_bricks','props':['minecraft:blast_furnace','minecraft:barrel','minecraft:anvil']},
            {'wall':'minecraft:dark_oak_planks','trim':'minecraft:polished_blackstone','wood':'minecraft:spruce_planks','roof':'minecraft:deepslate_bricks','accent':'minecraft:yellow_stained_glass','glass':'minecraft:orange_stained_glass','floor':'minecraft:polished_deepslate','props':['minecraft:barrel','minecraft:bookshelf','minecraft:lantern']},
            {'wall':'minecraft:polished_basalt','trim':'minecraft:crying_obsidian','wood':'minecraft:dark_oak_planks','roof':'minecraft:polished_blackstone_bricks','accent':'minecraft:purple_stained_glass','glass':'minecraft:magenta_stained_glass','floor':'minecraft:polished_blackstone','props':['minecraft:amethyst_block','minecraft:chain','minecraft:lectern']},
        ],
    },
    {
        'name': 'copper_civic', 'ground': 'minecraft:rooted_dirt', 'subsoil': 'minecraft:andesite',
        'rock': 'minecraft:granite', 'road': 'minecraft:cut_copper',
        'road_alt': 'minecraft:exposed_cut_copper', 'curb': 'minecraft:polished_andesite',
        'pavement': 'minecraft:stone_bricks', 'plaza': 'minecraft:oxidized_cut_copper',
        'wall': 'minecraft:bricks', 'trim': 'minecraft:chiseled_stone_bricks',
        'wood': 'minecraft:oak_planks', 'roof': 'minecraft:cut_copper',
        'accent': 'minecraft:orange_stained_glass', 'glass': 'minecraft:cyan_stained_glass',
        'light': 'minecraft:lantern', 'rubble': 'minecraft:cracked_stone_bricks',
        'styles': [
            {'wall':'minecraft:bricks','trim':'minecraft:cut_copper','wood':'minecraft:oak_planks','roof':'minecraft:cut_copper','accent':'minecraft:yellow_stained_glass','glass':'minecraft:light_blue_stained_glass','floor':'minecraft:polished_andesite','props':['minecraft:barrel','minecraft:lectern','minecraft:lantern']},
            {'wall':'minecraft:stone_bricks','trim':'minecraft:exposed_cut_copper','wood':'minecraft:spruce_planks','roof':'minecraft:stone_bricks','accent':'minecraft:cyan_stained_glass','glass':'minecraft:light_blue_stained_glass','floor':'minecraft:cracked_stone_bricks','props':['minecraft:bookshelf','minecraft:lectern','minecraft:barrel']},
            {'wall':'minecraft:terracotta','trim':'minecraft:cut_copper','wood':'minecraft:oak_planks','roof':'minecraft:oak_planks','accent':'minecraft:orange_stained_glass','glass':'minecraft:yellow_stained_glass','floor':'minecraft:coarse_dirt','props':['minecraft:barrel','minecraft:composter','minecraft:hay_block']},
            {'wall':'minecraft:bricks','trim':'minecraft:polished_andesite','wood':'minecraft:spruce_planks','roof':'minecraft:bricks','accent':'minecraft:orange_stained_glass','glass':'minecraft:gray_stained_glass','floor':'minecraft:stone_bricks','props':['minecraft:blast_furnace','minecraft:anvil','minecraft:chain']},
            {'wall':'minecraft:cut_copper','trim':'minecraft:oxidized_cut_copper','wood':'minecraft:dark_oak_planks','roof':'minecraft:cut_copper','accent':'minecraft:amethyst_block','glass':'minecraft:purple_stained_glass','floor':'minecraft:polished_andesite','props':['minecraft:amethyst_block','minecraft:lectern','minecraft:lightning_rod']},
        ],
    },
    {
        'name': 'overgrown_quarter', 'ground': 'minecraft:podzol', 'subsoil': 'minecraft:dirt',
        'rock': 'minecraft:cobblestone', 'road': 'minecraft:mossy_stone_bricks',
        'road_alt': 'minecraft:cracked_stone_bricks', 'curb': 'minecraft:stone_bricks',
        'pavement': 'minecraft:moss_block', 'plaza': 'minecraft:mossy_stone_bricks',
        'wall': 'minecraft:mossy_cobblestone', 'trim': 'minecraft:stone_bricks',
        'wood': 'minecraft:spruce_planks', 'roof': 'minecraft:spruce_planks',
        'accent': 'minecraft:green_stained_glass', 'glass': 'minecraft:lime_stained_glass',
        'light': 'minecraft:lantern', 'rubble': 'minecraft:mossy_cobblestone',
        'styles': [
            {'wall':'minecraft:mossy_stone_bricks','trim':'minecraft:stone_bricks','wood':'minecraft:spruce_planks','roof':'minecraft:spruce_planks','accent':'minecraft:green_stained_glass','glass':'minecraft:lime_stained_glass','floor':'minecraft:cracked_stone_bricks','props':['minecraft:bookshelf','minecraft:barrel','minecraft:lantern']},
            {'wall':'minecraft:cobblestone','trim':'minecraft:mossy_stone_bricks','wood':'minecraft:dark_oak_planks','roof':'minecraft:stone_bricks','accent':'minecraft:green_stained_glass','glass':'minecraft:cyan_stained_glass','floor':'minecraft:stone_bricks','props':['minecraft:blast_furnace','minecraft:barrel','minecraft:chain']},
            {'wall':'minecraft:mossy_cobblestone','trim':'minecraft:stone_bricks','wood':'minecraft:oak_planks','roof':'minecraft:oak_planks','accent':'minecraft:lime_stained_glass','glass':'minecraft:green_stained_glass','floor':'minecraft:coarse_dirt','props':['minecraft:barrel','minecraft:composter','minecraft:hay_block']},
            {'wall':'minecraft:stone_bricks','trim':'minecraft:mossy_stone_bricks','wood':'minecraft:spruce_planks','roof':'minecraft:stone_bricks','accent':'minecraft:green_stained_glass','glass':'minecraft:light_blue_stained_glass','floor':'minecraft:cracked_stone_bricks','props':['minecraft:bookshelf','minecraft:lectern','minecraft:lantern']},
            {'wall':'minecraft:polished_deepslate','trim':'minecraft:mossy_stone_bricks','wood':'minecraft:dark_oak_planks','roof':'minecraft:deepslate_bricks','accent':'minecraft:amethyst_block','glass':'minecraft:purple_stained_glass','floor':'minecraft:polished_deepslate','props':['minecraft:amethyst_block','minecraft:chain','minecraft:lectern']},
        ],
    },
    {
        'name': 'frostline', 'ground': 'minecraft:gravel', 'subsoil': 'minecraft:stone',
        'rock': 'minecraft:andesite', 'road': 'minecraft:stone_bricks',
        'road_alt': 'minecraft:polished_diorite', 'curb': 'minecraft:polished_diorite',
        'pavement': 'minecraft:packed_ice', 'plaza': 'minecraft:blue_ice',
        'wall': 'minecraft:stone_bricks', 'trim': 'minecraft:polished_diorite',
        'wood': 'minecraft:spruce_planks', 'roof': 'minecraft:deepslate_bricks',
        'accent': 'minecraft:light_blue_stained_glass', 'glass': 'minecraft:cyan_stained_glass',
        'light': 'minecraft:soul_lantern', 'rubble': 'minecraft:andesite',
        'styles': [
            {'wall':'minecraft:stone_bricks','trim':'minecraft:polished_diorite','wood':'minecraft:spruce_planks','roof':'minecraft:deepslate_bricks','accent':'minecraft:light_blue_stained_glass','glass':'minecraft:cyan_stained_glass','floor':'minecraft:polished_diorite','props':['minecraft:bookshelf','minecraft:lantern','minecraft:barrel']},
            {'wall':'minecraft:polished_deepslate','trim':'minecraft:iron_block','wood':'minecraft:dark_oak_planks','roof':'minecraft:deepslate_tiles','accent':'minecraft:cyan_stained_glass','glass':'minecraft:gray_stained_glass','floor':'minecraft:deepslate_bricks','props':['minecraft:blast_furnace','minecraft:anvil','minecraft:chain']},
            {'wall':'minecraft:packed_ice','trim':'minecraft:blue_ice','wood':'minecraft:spruce_planks','roof':'minecraft:spruce_planks','accent':'minecraft:light_blue_stained_glass','glass':'minecraft:blue_stained_glass','floor':'minecraft:gravel','props':['minecraft:barrel','minecraft:composter','minecraft:lantern']},
            {'wall':'minecraft:bricks','trim':'minecraft:polished_diorite','wood':'minecraft:spruce_planks','roof':'minecraft:stone_bricks','accent':'minecraft:light_blue_stained_glass','glass':'minecraft:gray_stained_glass','floor':'minecraft:stone_bricks','props':['minecraft:smoker','minecraft:barrel','minecraft:anvil']},
            {'wall':'minecraft:polished_deepslate','trim':'minecraft:amethyst_block','wood':'minecraft:dark_oak_planks','roof':'minecraft:polished_blackstone_bricks','accent':'minecraft:amethyst_block','glass':'minecraft:purple_stained_glass','floor':'minecraft:polished_deepslate','props':['minecraft:amethyst_block','minecraft:chain','minecraft:lectern']},
        ],
    },
]


class City:
    def __init__(self, seed, theme, variant):
        self.rng = random.Random(seed)
        self.theme = theme
        self.variant = variant
        self.blocks = {}
        self.palette = []
        self.palette_ids = {}
        self.height_map = [[ANCHOR_Y for _ in range(D)] for _ in range(W)]
        self.protected_chests = set()
        self.protected_doors = set()
        self.buildings = []
        self._road_cache = {}
        self._road_segments = None
        self.poi_positions = []
        self.support_columns = []
        self.external_stair_specs = []
        self.protected_supports = set()
        self.protected_stairs = {}

    def state(self, name, props=None):
        props = props or {}
        key = (name, tuple(sorted((str(k), str(v)) for k, v in props.items())))
        if key not in self.palette_ids:
            idx = len(self.palette_ids)
            self.palette_ids[key] = idx
            compound = [('Name', STRING, name)]
            if props:
                compound.append(('Properties', COMPOUND, [(k, STRING, v) for k, v in sorted(props.items())]))
            self.palette.append(compound)
        return self.palette_ids[key]

    def put(self, x, y, z, name, props=None, nbt=None, chance=1.0):
        if not (0 <= x < W and 0 <= y < H and 0 <= z < D):
            return
        if (x, y, z) in self.protected_chests and name != 'minecraft:chest':
            return
        if (x, y, z) in self.protected_doors and name != 'minecraft:dark_oak_door':
            return
        if (x, y, z) in self.protected_supports:
            existing = self.blocks.get((x, y, z))
            if existing is not None:
                current_name = next(v for k, t, v in self.palette[existing[0]] if k == 'Name')
                if current_name != name:
                    return
        if (x, y, z) in self.protected_stairs:
            existing = self.blocks.get((x, y, z))
            if existing is not None:
                entry = self.palette[existing[0]]
                current_name = next(v for k, t, v in entry if k == 'Name')
                current_props_raw = next((v for k, t, v in entry if k == 'Properties'), [])
                current_props = {k: v for k, t, v in current_props_raw}
                requested_props = {str(k): str(v) for k, v in (props or {}).items()}
                if current_name != name or current_props != requested_props:
                    return
        if chance < 1 and self.rng.random() > chance:
            return
        idx = self.state(name, props)
        self.blocks[(x, y, z)] = (idx, nbt)
        if name == 'minecraft:dark_oak_door':
            self.protected_doors.add((x, y, z))

    def stair(self, x, y, z, block, facing='north', half='bottom'):
        props = {'facing': facing, 'half': half, 'shape': 'straight', 'waterlogged': 'false'}
        self.put(x, y, z, block, props)
        cell = self.blocks.get((x, y, z))
        if cell is not None:
            entry = self.palette[cell[0]]
            actual_name = next(v for k, t, v in entry if k == 'Name')
            actual_props_raw = next((v for k, t, v in entry if k == 'Properties'), [])
            actual_props = {k: v for k, t, v in actual_props_raw}
            if actual_name == block and actual_props == props:
                self.protected_stairs[(x, y, z)] = cell[0]
                return True
        return False

    def slab(self, x, y, z, block, half='bottom'):
        self.put(x, y, z, block, {'type': half, 'waterlogged': 'false'})

    @staticmethod
    def stairwell_bounds(x1, z1):
        # Two-block-wide, four-step stair shaft. All current building footprints
        # are at least 8x8, so this stays inside every floor including setbacks.
        return (x1 + 2, x1 + 3, z1 + 2, z1 + 5)

    @staticmethod
    def in_stairwell(x, z, shaft):
        sx1, sx2, sz1, sz2 = shaft
        return sx1 <= x <= sx2 and sz1 <= z <= sz2

    def draw_internal_stairwell(self, x1, z1, x2, z2, base_y, floors, style):
        """Build connected alternating stair flights with real floor openings.

        Each storey is four blocks high. A flight rises north, the next south,
        so the player arrives at the opposite end of the shaft and can continue
        without a disconnected or sideways stair run.
        """
        sx1, sx2, sz1, sz2 = self.stairwell_bounds(x1, z1)
        stairs = self.style_stairs(style)
        fence = 'minecraft:dark_oak_fence'
        for level in range(floors - 1):
            floor_y = base_y + level * 4
            if level % 2 == 0:
                # Flight A occupies the west lane and rises north.
                lane_x = sx1
                z_path = list(range(sz2, sz1 - 1, -1))
                facing = 'north'
            else:
                # Flight B occupies the east lane and rises south. It begins
                # beside the previous landing, creating a readable U-turn.
                lane_x = sx2
                z_path = list(range(sz1, sz2 + 1))
                facing = 'south'

            for step, z in enumerate(z_path):
                step_y = floor_y + 1 + step
                self.stair(lane_x, step_y, z, stairs, facing)

            # Guard rails sit on the two outside edges of the shaft; the other
            # lane is reserved for the return flight, never filled by a second
            # parallel stair run at the same elevation.
            for z in range(sz1, sz2 + 1):
                self.put(sx1 - 1, floor_y + 1, z, fence)
                self.put(sx2 + 1, floor_y + 1, z, fence)

        # Both ends stay open at each landing so the staircase connects to the floor.

    def add_support_column(self, x, z, top_y, material, ground_y=None):
        """Support an exterior platform from terrain to its underside."""
        if ground_y is None:
            ground_y = self.height_map[max(0, min(W - 1, x))][max(0, min(D - 1, z))]
        start_y = max(ground_y + 1, 1)
        for yy in range(start_y, top_y):
            self.put(x, yy, z, material)
            if (x, yy, z) in self.blocks:
                self.protected_supports.add((x, yy, z))
        self.support_columns.append((x, z, top_y, ground_y, material))

    @staticmethod
    def style_stairs(style):
        wall = style.get('wall', 'minecraft:stone_bricks')
        mapping = {
            'minecraft:deepslate_bricks':'minecraft:deepslate_brick_stairs',
            'minecraft:polished_blackstone_bricks':'minecraft:polished_blackstone_brick_stairs',
            'minecraft:bricks':'minecraft:brick_stairs',
            'minecraft:oak_planks':'minecraft:oak_stairs',
            'minecraft:spruce_planks':'minecraft:spruce_stairs',
            'minecraft:dark_oak_planks':'minecraft:dark_oak_stairs',
            'minecraft:stone_bricks':'minecraft:stone_brick_stairs',
            'minecraft:mossy_stone_bricks':'minecraft:mossy_stone_brick_stairs',
            'minecraft:cut_copper':'minecraft:cut_copper_stairs',
            'minecraft:polished_deepslate':'minecraft:deepslate_brick_stairs',
        }
        return style.get('stairs', mapping.get(wall, 'minecraft:stone_brick_stairs'))

    @staticmethod
    def style_slab(style):
        wall = style.get('wall', 'minecraft:stone_bricks')
        mapping = {
            'minecraft:deepslate_bricks':'minecraft:deepslate_brick_slab',
            'minecraft:polished_blackstone_bricks':'minecraft:polished_blackstone_brick_slab',
            'minecraft:bricks':'minecraft:brick_slab',
            'minecraft:oak_planks':'minecraft:oak_slab',
            'minecraft:spruce_planks':'minecraft:spruce_slab',
            'minecraft:dark_oak_planks':'minecraft:dark_oak_slab',
            'minecraft:stone_bricks':'minecraft:stone_brick_slab',
            'minecraft:mossy_stone_bricks':'minecraft:mossy_stone_brick_slab',
            'minecraft:cut_copper':'minecraft:cut_copper_slab',
            'minecraft:polished_deepslate':'minecraft:deepslate_brick_slab',
        }
        return style.get('slab', mapping.get(wall, 'minecraft:stone_brick_slab'))

    def chest(self, x, y, z, loot):
        # Never count a cache as placed until the block really exists in the plan.
        # POI supports, roof columns or stair guards can occupy the preferred cell.
        nbt = [
            ('id', STRING, 'minecraft:chest'),
            ('LootTable', STRING, loot),
            ('LootTableSeed', LONG, 0),
        ]
        forbidden_below = {
            'minecraft:air','minecraft:water','minecraft:lava','minecraft:chain',
            'minecraft:iron_bars','minecraft:dark_oak_fence','minecraft:oak_fence',
            'minecraft:spruce_fence','minecraft:glass_pane','minecraft:lantern',
            'minecraft:soul_lantern','minecraft:dead_bush'
        }
        offsets=[(0,0),(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,1),(1,-1),(-1,-1),
                 (2,0),(-2,0),(0,2),(0,-2)]
        for dx,dz in offsets:
            px,pz=x+dx,z+dz
            if not (1<=px<W-1 and 1<=pz<D-1 and 1<=y<H-1):
                continue
            pos=(px,y,pz)
            if pos in self.protected_chests or pos in self.protected_doors or pos in self.protected_supports or pos in self.protected_stairs:
                continue
            current=self.blocks.get(pos)
            if current is not None:
                current_name=next(v for k,t,v in self.palette[current[0]] if k=='Name')
                if current_name!='minecraft:air':
                    continue
            below=(px,y-1,pz)
            support=self.blocks.get(below)
            support_name=next(v for k,t,v in self.palette[support[0]] if k=='Name') if support else 'minecraft:air'
            if support_name in forbidden_below:
                self.put(px,y-1,pz,self.theme['pavement'])
                support=self.blocks.get(below)
                support_name=next(v for k,t,v in self.palette[support[0]] if k=='Name') if support else 'minecraft:air'
            if support_name in forbidden_below:
                continue
            self.put(px,y,pz,'minecraft:chest',{'facing':'north','type':'single','waterlogged':'false'},nbt)
            placed=self.blocks.get(pos)
            placed_name=next(v for k,t,v in self.palette[placed[0]] if k=='Name') if placed else 'minecraft:air'
            if placed_name=='minecraft:chest':
                self.protected_chests.add(pos)
                return pos
        raise RuntimeError(f'Could not place supported loot chest {loot} near {(x,y,z)}; all candidate cells are occupied')

    def make_height_map(self):
        # An irregular, rolling landform: unlike v12.2, the outer 17-block rim
        # does not collapse to one flat Y level. This avoids the visible square plinth.
        for x in range(W):
            for z in range(D):
                broad = value_noise(1100 + self.variant * 211, x, z, 39) * 3.0
                medium = value_noise(2100 + self.variant * 317, x, z, 17) * 1.55
                fine = value_noise(3100 + self.variant * 419, x, z, 7) * 0.72
                hill_a = 3.2 * (2.71828 ** (-(((x - 96) ** 2) / 650 + ((z - 28) ** 2) / 430)))
                hill_b = 2.2 * (2.71828 ** (-(((x - 24) ** 2) / 520 + ((z - 102) ** 2) / 620)))
                basin = -2.0 * (2.71828 ** (-(((x - 30) ** 2) / 420 + ((z - 35) ** 2) / 500)))
                ridge = 2.4 * (2.71828 ** (-(((x - 20) ** 2) / 950 + ((z - 58) ** 2) / 250)))
                edge = min(x, z, W - 1 - x, D - 1 - z)
                fade = 0.42 + 0.58 * smooth(min(1.0, edge / 24.0))
                relief = (broad + medium + fine + hill_a + hill_b + basin + ridge) * fade
                h = int(round(ANCHOR_Y - 1 + relief))
                self.height_map[x][z] = max(4, min(17, h))

        # Slightly raised natural shoulders around the outskirts; deliberately
        # broken into irregular ridges rather than a continuous retaining wall.
        for x in range(W):
            for z in range(D):
                edge = min(x, z, W - 1 - x, D - 1 - z)
                if edge < 11:
                    noise = value_noise(5000 + self.variant * 31, x, z, 8)
                    self.height_map[x][z] = max(3, min(15, self.height_map[x][z] + int(round((1-edge/11)*noise*2.0))))

        # Keep the forum level enough for traversal, but preserve a shallow
        # natural apron rather than a large square pad.
        plaza_y = ANCHOR_Y - 1
        for x in range(54,75):
            for z in range(54,75):
                d=((x-64)**2+(z-64)**2)**0.5
                if d <= 8:
                    self.height_map[x][z] = plaza_y
                elif d <= 10:
                    self.height_map[x][z] = int(round((self.height_map[x][z] + plaza_y)/2))

    def build_terrain(self):
        rng = self.rng
        for x in range(W):
            for z in range(D):
                top = self.height_map[x][z]
                edge = min(x, z, W - 1 - x, D - 1 - z)
                slope = max(abs(self.height_map[x][z] - self.height_map[max(0,x-1)][z]),
                            abs(self.height_map[x][z] - self.height_map[min(W-1,x+1)][z]),
                            abs(self.height_map[x][z] - self.height_map[x][max(0,z-1)]),
                            abs(self.height_map[x][z] - self.height_map[x][min(D-1,z+1)]))
                for y in range(0, top - 2):
                    if y <= 1:
                        block = self.theme['subsoil']
                    elif y <= top - 5:
                        block = self.theme['rock'] if rng.random() < 0.26 else self.theme['subsoil']
                    else:
                        block = rng.choice([self.theme['subsoil'], 'minecraft:stone', 'minecraft:andesite', 'minecraft:gravel'])
                    self.put(x, y, z, block)
                self.put(x, top - 2, z, rng.choice([self.theme['subsoil'], self.theme['ground']]))
                self.put(x, top - 1, z, rng.choice([self.theme['ground'], 'minecraft:coarse_dirt', 'minecraft:gravel']))
                if slope >= 3 and rng.random() < 0.62:
                    surface = rng.choice([self.theme['rock'], self.theme['rubble'], 'minecraft:stone'])
                else:
                    surface = rng.choices([self.theme['ground'], 'minecraft:coarse_dirt', 'minecraft:podzol',
                                           'minecraft:rooted_dirt', 'minecraft:gravel', 'minecraft:moss_block'],
                                          [34,20,12,10,14,10])[0]
                # A few natural grass patches help the city edge merge into the biome.
                if edge <= 12 and rng.random() < 0.34:
                    surface = 'minecraft:grass_block'
                elif edge >= 9 and rng.random() < 0.075:
                    surface = 'minecraft:grass_block'
                self.put(x, top, z, surface)

        # Broken rock shelves and stepped outcrops on steeper faces.
        for x in range(1, W-1):
            for z in range(1, D-1):
                here = self.height_map[x][z]
                neighbors = [self.height_map[x-1][z], self.height_map[x+1][z],
                             self.height_map[x][z-1], self.height_map[x][z+1]]
                if max(neighbors) - min(neighbors) >= 3:
                    low = min(neighbors)
                    for y in range(low + 1, here):
                        if (x + z + y + self.variant) % 4 != 0:
                            self.put(x, y, z, self.theme['rock'])

    def road_segments(self):
        if self._road_segments is None:
            self._road_segments = [
                # Four slightly winding boulevards entering the central forum.
                ([(0,66),(15,61),(33,68),(49,62),(64,64)],4.2,'main'),
                ([(64,64),(82,69),(99,61),(114,66),(128,60)],4.2,'main'),
                ([(65,0),(61,17),(68,35),(62,49),(64,64)],4.2,'main'),
                ([(64,64),(59,82),(67,98),(59,114),(63,128)],4.2,'main'),
                # Four diagonal district streets; these are narrower and less regular.
                ([(5,8),(20,22),(36,18),(52,38)],2.8,'side'),
                ([(75,7),(91,20),(108,15),(123,39)],2.8,'side'),
                ([(5,91),(22,105),(39,98),(54,120)],2.8,'side'),
                ([(74,86),(91,103),(108,97),(123,120)],2.8,'side'),
                # Short links between district lanes and the central square.
                ([(26,43),(39,48),(51,56),(64,64)],2.25,'side'),
                ([(102,42),(89,49),(77,57),(64,64)],2.25,'side'),
                ([(25,84),(39,78),(52,70),(64,64)],2.25,'side'),
                ([(102,85),(88,79),(76,71),(64,64)],2.25,'side'),
            ]
        return self._road_segments

    @staticmethod
    def _segment_distance(px,pz,x1,z1,x2,z2):
        dx,dz=x2-x1,z2-z1
        length2=dx*dx+dz*dz
        if length2 <= 1e-9:
            return ((px-x1)**2+(pz-z1)**2)**0.5,0.0
        t=max(0.0,min(1.0,((px-x1)*dx+(pz-z1)*dz)/length2))
        qx,qz=x1+t*dx,z1+t*dz
        return ((px-qx)**2+(pz-qz)**2)**0.5,t

    def road_metrics(self,x,z):
        key=(x,z)
        if key in self._road_cache:
            return self._road_cache[key]
        best=(999.0,None,0.0,0.0,0.0)
        for points,width,kind in self.road_segments():
            traversed=0.0
            for i in range(len(points)-1):
                x1,z1=points[i]; x2,z2=points[i+1]
                dist,t=self._segment_distance(x,z,x1,z1,x2,z2)
                seg=((x2-x1)**2+(z2-z1)**2)**0.5
                if dist < best[0]:
                    best=(dist,kind,width,traversed+t*seg,seg)
                traversed += seg
        self._road_cache[key]=best
        return best

    def road_kind(self, x, z):
        dist,kind,width,along,seg=self.road_metrics(x,z)
        return kind if dist <= width else None

    def build_roads(self):
        for x in range(W):
            for z in range(D):
                dist,kind,width,along,seg=self.road_metrics(x,z)
                if dist > width + 2.25:
                    continue
                y=self.height_map[x][z]
                if dist > width + 1.35:
                    # Walkable verge: coarse paving fades into soil, not a hard slab.
                    block = self.theme['pavement'] if (x*7+z*3+self.variant)%5 else 'minecraft:gravel'
                elif dist > width + 0.35:
                    block = self.theme['curb']
                elif dist <= 0.72:
                    # Dashed centre inlay; the alternating blocks read as a street marking.
                    block = self.theme['road_alt'] if int(along)%9 in (0,1,2) else self.theme['road']
                elif (int(along)//5 + int(dist*2) + self.variant)%7 == 0:
                    block = self.theme['road_alt']
                elif (x*11+z*7+self.variant)%19 == 0:
                    block = 'minecraft:gravel'
                elif (x+z+self.variant)%23 == 0:
                    block = self.theme['rubble']
                else:
                    block = self.theme['road']
                self.put(x,y,z,block)
                # Drain channels and scattered weeds at the outer edge of quieter lanes.
                if kind=='side' and width-0.65 <= dist <= width+0.25 and (x+z)%8==0:
                    self.put(x,y+1,z,'minecraft:dead_bush',chance=0.22)

        # Broken pedestrian crossings at the four boulevard approaches.
        crossings=[[(58,57),(59,58),(60,59),(61,60),(62,61)],
                   [(66,57),(67,58),(68,59),(69,60),(70,61)],
                   [(58,70),(59,69),(60,68),(61,67),(62,66)],
                   [(66,70),(67,69),(68,68),(69,67),(70,66)]]
        for crossing in crossings:
            for cx,cz in crossing:
                for dx,dz in [(-1,0),(1,0),(0,-1),(0,1)]:
                    px,pz=cx+dx,cz+dz
                    if 0<=px<W and 0<=pz<D:
                        self.put(px,self.height_map[px][pz],pz,self.theme['pavement'])

        # Street lamps use substantial bases and short brackets, never bare columns.
        lamp_positions=[(17,63),(39,65),(86,65),(110,64),(63,18),(65,43),
                        (62,86),(63,109),(25,23),(104,18),(23,105),(106,103),
                        (45,45),(83,45),(43,84),(86,84)]
        for x,z in lamp_positions:
            if not (2<=x<W-2 and 2<=z<D-2):
                continue
            y=self.height_map[x][z]
            self.put(x,y+1,z,self.theme['trim'])
            self.put(x,y+2,z,'minecraft:stone_brick_wall')
            self.put(x,y+3,z,self.theme['trim'])
            self.put(x,y+4,z,self.theme['light'],{'hanging':'false','waterlogged':'false'})
            # Side bracket is a short supported lamp arm, not a chain floating
            # under a lantern marked as hanging.
            self.put(x+1,y+2,z,self.theme['trim'])
            self.put(x+1,y+3,z,self.theme['light'],{'hanging':'false','waterlogged':'false'})

    def build_path(self, x1, z1, x2, z2, width=3):
        # Shorter connecting walks between the avenue, plaza and quieter plots.
        dx = 1 if x2 >= x1 else -1
        dz = 1 if z2 >= z1 else -1
        x, z = x1, z1
        while True:
            for off in range(-width//2, width//2 + 1):
                px, pz = x + off, z
                if 0 <= px < W and 0 <= pz < D and self.road_kind(px,pz) is None:
                    y = self.height_map[px][pz]
                    block = self.theme['pavement'] if (px + pz) % 4 else self.theme['road_alt']
                    self.put(px,y,pz,block)
            if x == x2 and z == z2:
                break
            if x != x2:
                x += dx
            elif z != z2:
                z += dz

    def building_plots(self):
        # Precompute the road-distance field once and share it across all five city palettes.
        # The street plan is geometrically identical; only materials and details vary.
        global _SHARED_ROAD_CACHE
        if _SHARED_ROAD_CACHE is None:
            for rx in range(W):
                for rz in range(D):
                    self.road_metrics(rx,rz)
            _SHARED_ROAD_CACHE = self._road_cache
        else:
            self._road_cache = _SHARED_ROAD_CACHE
        zones=[(3,3,58,58),(70,3,124,58),(3,70,58,124),(70,70,124,124)]
        shapes=['corner_mansion','rowhouse','courtyard','foundry','observatory','market_hall',
                'chapel','tenement','guildhall','waterworks','watchhouse']
        loot_categories=['archives','workshop','market','residential','observatory']
        deck=shapes*4
        self.rng.shuffle(deck)
        self.buildings=[]
        index=0
        for district,(xmin,zmin,xmax,zmax) in enumerate(zones):
            accepted=[]
            attempts=0
            while len(accepted)<BUILDINGS_PER_DISTRICT and attempts<9000:
                attempts+=1
                # The district's anchor landmark is larger; the rest vary in footprint.
                landmark=(len(accepted)==0)
                if landmark:
                    width=self.rng.randint(14,18); depth=self.rng.randint(13,18)
                else:
                    width=self.rng.randint(8,12); depth=self.rng.randint(8,12)
                x1=self.rng.randint(xmin+1,max(xmin+1,xmax-width))
                z1=self.rng.randint(zmin+1,max(zmin+1,zmax-depth))
                x2=x1+width-1; z2=z1+depth-1
                # Keep the central forum and every road/sidewalk clear.
                cx=(x1+x2)//2; cz=(z1+z2)//2
                if (cx-64)**2+(cz-64)**2 < 15*15:
                    continue
                road_hit=False
                for px in range(x1-1,x2+2,3):
                    for pz in range(z1-1,z2+2,3):
                        if 0<=px<W and 0<=pz<D:
                            dist,kind,rw,along,seg=self.road_metrics(px,pz)
                            if dist < rw+0.25:
                                road_hit=True; break
                    if road_hit: break
                if road_hit:
                    continue
                # Lots do not overlap; narrow service alleys remain between them.
                if any(not (x2+1 < ax1 or x1-1 > ax2 or z2+1 < az1 or z1-1 > az2)
                       for ax1,az1,ax2,az2 in accepted):
                    continue
                vals=[self.height_map[x][z] for x in range(x1,x2+1) for z in range(z1,z2+1)]
                base_y=sorted(vals)[len(vals)//2]
                for x in range(x1-1,x2+2):
                    for z in range(z1-1,z2+2):
                        if 0<=x<W and 0<=z<D:
                            if x1<=x<=x2 and z1<=z<=z2:
                                self.height_map[x][z]=base_y
                            elif abs(self.height_map[x][z]-base_y)<=2:
                                self.height_map[x][z]=int(round((self.height_map[x][z]+base_y)/2))
                # Keep each quadrant visually coherent instead of mixing five unrelated palettes street by street.
                style=self.theme['styles'][district % len(self.theme['styles'])]
                shape=deck[index % len(deck)]
                floors=self.rng.choices([3,4,5],[20,55,25])[0]
                if landmark:
                    floors=5
                category=self.rng.choice(loot_categories)
                accepted.append((x1,z1,x2,z2))
                index+=1
                self.buildings.append((x1,z1,x2,z2,base_y,floors,shape,style,category,index))
            if len(accepted)<BUILDINGS_PER_DISTRICT:
                raise RuntimeError(f'City district {district+1}: placed only {len(accepted)}/{BUILDINGS_PER_DISTRICT} buildings after {attempts} attempts')

        # A few service lanes connect the irregular building clusters without
        # forcing a regular grid. They are short, broken paths, not full-width plates.
        self.extra_paths=[((18,42),(37,47)),((91,43),(108,48)),
                          ((18,86),(37,81)),((91,85),(109,80))]

    def shape_cut(self,x,z,x1,z1,x2,z2,shape,level):
        # v12.7: buildings are structurally enclosed. The former shape cuts
        # removed whole wall corners, side strips and interior floor tiles,
        # which appeared as arbitrary holes in generated buildings. Shape
        # variety is now expressed by rooflines, balconies and facade details.
        return False

    def draw_floor_plate(self, x1,z1,x2,z2,y,block,shape,level,opening=None):
        for x in range(x1,x2+1):
            for z in range(z1,z2+1):
                if self.shape_cut(x,z,x1,z1,x2,z2,shape,level):
                    continue
                if opening is not None and self.in_stairwell(x,z,opening):
                    continue
                self.put(x,y,z,block)

    def draw_walls(self,x1,z1,x2,z2,y0,y1,style,shape,level,door_x):
        wall,trim,glass=style['wall'],style['trim'],style['glass']
        floor_index=max(0,(y0-1)//4)
        for y in range(y0,y1+1):
            for x in range(x1,x2+1):
                for z in (z1,z2):
                    if self.shape_cut(x,z,x1,z1,x2,z2,shape,level):
                        continue
                    front=(z==z2)
                    corner=x in (x1,x2)
                    doorway=(level==0 and front and x==door_x and y in (y0,y0+1))
                    if doorway: continue
                    rel=x-x1
                    # Facade shell stays solid. v12.8 used frequent 2x2 glass
                    # openings here; with ruins and dark shaders these read as
                    # missing wall chunks. Windows are now added as small,
                    # backed 1x1 details by add_architecture_details().
                    if corner or rel%5==0:
                        self.put(x,y,z,trim if y%4 in (0,1) else wall)
                    else:
                        self.put(x,y,z,wall)
            # Side walls must be emitted in their own z loop. In v12.6 this
            # loop was accidentally nested under the front/back z=(z1,z2)
            # loop, making the condition z1 < z < z2 impossible and leaving
            # both long side facades completely absent.
            for x in (x1,x2):
                for z in range(z1+1,z2):
                    if self.shape_cut(x,z,x1,z1,x2,z2,shape,level):
                        continue
                    rel=z-z1
                    # Keep both side walls continuous; avoid tall transparent
                    # slots that look like missing masonry from a distance.
                    if rel%5==0:
                        self.put(x,y,z,trim if y%4 in (0,1) else wall)
                    else:
                        self.put(x,y,z,wall)
        # Projecting stone string courses give every storey a readable division.
        band=y1+1
        for x in range(x1,x2+1):
            for z in (z1,z2):
                if not self.shape_cut(x,z,x1,z1,x2,z2,shape,level):
                    self.slab(x,band,z,self.style_slab(style),'top')
        for z in range(z1+1,z2):
            for x in (x1,x2):
                if not self.shape_cut(x,z,x1,z1,x2,z2,shape,level):
                    self.slab(x,band,z,self.style_slab(style),'top')

    def add_balcony(self, x1, z1, x2, z2, y, style, base_y, side='front'):
        block = self.style_slab(style)
        support = style['trim']
        if side == 'front':
            z = z2 + 1
            xs = list(range(x1 + 2, x2 - 1))
            for x in xs:
                self.slab(x, y, z, block)
                if x % 2 == 0:
                    self.put(x, y + 1, z, 'minecraft:iron_bars')
            support_xs = sorted(set((x1 + 2, (x1 + x2) // 2, x2 - 2)))
            for x in support_xs:
                self.add_support_column(x, z, y, support, self.height_map[x][z])
            for x in (x1 + 2, x2 - 2):
                self.slab(x, y, z, block)
        else:
            x = x2 + 1
            zs = list(range(z1 + 2, z2 - 1))
            for z in zs:
                self.slab(x, y, z, block)
                if z % 2 == 0:
                    self.put(x, y + 1, z, 'minecraft:iron_bars')
            support_zs = sorted(set((z1 + 2, (z1 + z2) // 2, z2 - 2)))
            for z in support_zs:
                self.add_support_column(x, z, y, support, self.height_map[x][z])

    def add_gable_roof(self,x1,z1,x2,z2,y,style,axis='z'):
        roof, stairs = style['roof'], self.style_stairs(style)
        if axis == 'z':
            half = max(1,(z2-z1)//2)
            for step in range(half+1):
                yy = y + step
                za, zb = z1 + step, z2 - step
                if za <= zb:
                    for x in range(x1-1,x2+2):
                        self.stair(x,yy,za,stairs,'south')
                        if zb != za:
                            self.stair(x,yy,zb,stairs,'north')
            ridge_z = (z1+z2)//2
            for x in range(x1-1,x2+2):
                self.slab(x,y+half,ridge_z,self.style_slab(style),'top')
        else:
            half = max(1,(x2-x1)//2)
            for step in range(half+1):
                yy = y + step
                xa, xb = x1 + step, x2 - step
                if xa <= xb:
                    for z in range(z1-1,z2+2):
                        self.stair(xa,yy,z,stairs,'east')
                        if xb != xa:
                            self.stair(xb,yy,z,stairs,'west')
            ridge_x = (x1+x2)//2
            for z in range(z1-1,z2+2):
                self.slab(ridge_x,y+half,z,self.style_slab(style),'top')

    def add_roof(self,x1,z1,x2,z2,roof_y,style,shape,index):
        roof=style['roof']; slab=self.style_slab(style); stairs=self.style_stairs(style)
        width=x2-x1+1; depth=z2-z1+1
        kind={
            'rowhouse':0,'tenement':0,'chapel':0,'corner_mansion':1,
            'courtyard':2,'foundry':3,'market_hall':3,
            'observatory':4,'waterworks':4,'watchhouse':1,'guildhall':1
        }.get(shape,(index+self.variant)%5)
        if kind==0:
            # Fully surfaced gable roof. Every cross-section row receives a
            # continuous roofing skin, rather than only two exposed edge rails.
            # The solid deck below is the inner ceiling; the triangular end
            # walls close the attic so no view to the sky remains.
            axis='z' if index%2 else 'x'
            if axis=='z':
                half=max(2,(depth-1)//2)
                ridge_z=(z1+z2)//2
                # Continuous stepped roof skin from both eaves to the ridge.
                for z in range(z1,z2+1):
                    rise=min(z-z1,z2-z)
                    top_y=roof_y+1+rise
                    for x in range(x1,x2+1):
                        self.put(x,top_y,z,roof)
                # Close both triangular gable faces from ceiling to roof skin.
                for end_x in (x1,x2):
                    for z in range(z1,z2+1):
                        rise=min(z-z1,z2-z)
                        top_y=roof_y+1+rise
                        for yy in range(roof_y+1,top_y+1):
                            edge=(z in (z1,z2) or yy==top_y)
                            self.put(end_x,yy,z,style['trim'] if edge else style['wall'])
                    if half>=3:
                        # Small centred attic window; it replaces masonry, not
                        # the structural roof edge.
                        self.put(end_x,roof_y+2,ridge_z,style['glass'])
                        self.put(end_x,roof_y+3,ridge_z,style['glass'])
                # Short ridge coping sits directly on the continuous roof skin.
                for x in range(x1,x2+1):
                    self.slab(x,roof_y+2+half,ridge_z,slab,'top')
            else:
                half=max(2,(width-1)//2)
                ridge_x=(x1+x2)//2
                for x in range(x1,x2+1):
                    rise=min(x-x1,x2-x)
                    top_y=roof_y+1+rise
                    for z in range(z1,z2+1):
                        self.put(x,top_y,z,roof)
                for end_z in (z1,z2):
                    for x in range(x1,x2+1):
                        rise=min(x-x1,x2-x)
                        top_y=roof_y+1+rise
                        for yy in range(roof_y+1,top_y+1):
                            edge=(x in (x1,x2) or yy==top_y)
                            self.put(x,yy,end_z,style['trim'] if edge else style['wall'])
                    if half>=3:
                        self.put(ridge_x,roof_y+2,end_z,style['glass'])
                        self.put(ridge_x,roof_y+3,end_z,style['glass'])
                for z in range(z1,z2+1):
                    self.slab(ridge_x,roof_y+2+half,z,slab,'top')
        elif kind==1:
            # Mansard roof with a continuous deck, capped parapet and a real 3x3 roof-access hut.
            for x in range(x1,x2+1):
                for z in range(z1,z2+1):
                    self.put(x,roof_y,z,roof)
            for x in range(x1,x2+1):
                self.put(x,roof_y+1,z1,style['trim']); self.put(x,roof_y+1,z2,style['trim'])
            for z in range(z1+1,z2):
                self.put(x1,roof_y+1,z,style['trim']); self.put(x2,roof_y+1,z,style['trim'])
            tx=x2-4 if index%2 else x1+2; tz=z1+2
            for yy in range(roof_y+1,roof_y+4):
                for xx in range(tx,tx+3):
                    for zz in range(tz,tz+3):
                        if xx in (tx,tx+2) or zz in (tz,tz+2):
                            self.put(xx,yy,zz,style['trim'] if yy==roof_y+1 else style['wall'])
            # Narrow glazed vent and a full cap; no isolated one-block chimney tower.
            self.put(tx+1,roof_y+2,tz,style['glass'])
            for xx in range(tx-1,tx+4):
                for zz in range(tz-1,tz+4):
                    self.slab(xx,roof_y+4,zz,slab,'top')
            self.put(tx+1,roof_y+5,tz+1,self.theme['light'],{'hanging':'false','waterlogged':'false'})
        elif kind==2:
            # Roof garden: solid waterproof deck, continuous parapet, deliberate green court.
            for x in range(x1,x2+1):
                self.put(x,roof_y+1,z1,style['trim']); self.put(x,roof_y+1,z2,style['trim'])
            for z in range(z1+1,z2):
                self.put(x1,roof_y+1,z,style['trim']); self.put(x2,roof_y+1,z,style['trim'])
            gx1,gx2=x1+2,x2-2; gz1,gz2=z1+2,z2-2
            for x in range(gx1,gx2+1):
                for z in range(gz1,gz2+1):
                    if (x+z+index)%5==0:
                        self.put(x,roof_y+1,z,'minecraft:moss_block')
                    elif (x+z)%4==0:
                        self.put(x,roof_y+1,z,'minecraft:mossy_stone_bricks')
            for x,z in [(gx1,gz1),(gx2,gz1),(gx1,gz2),(gx2,gz2)]:
                self.put(x,roof_y+2,z,style['trim'])
                self.put(x,roof_y+3,z,self.theme['light'],{'hanging':'false','waterlogged':'false'})
        elif kind==3:
            # Industrial roof: clean sealed roof with two inset clerestory skylights.
            # The old sawtooth profile read as long floating brick ledges in-game.
            for x in range(x1,x2+1):
                self.put(x,roof_y+1,z1,style['trim']); self.put(x,roof_y+1,z2,style['trim'])
            for z in range(z1+1,z2):
                self.put(x1,roof_y+1,z,style['trim']); self.put(x2,roof_y+1,z,style['trim'])
            center_z=(z1+z2)//2
            for x in range(x1+2,x2-1):
                self.put(x,roof_y+1,center_z,style['glass'])
            for offset in (-1,1):
                frame_z=center_z+offset
                for x in range(x1+2,x2-1):
                    self.put(x,roof_y+1,frame_z,style['trim'])
            for x in (x1+2,x2-2):
                self.put(x,roof_y+2,center_z,style['trim'])
        else:
            # Observatory/waterworks: solid stepped dome sitting on a complete flat roof deck.
            cx,cz=(x1+x2)//2,(z1+z2)//2
            radius=max(3,min(6,min(width,depth)//2-1))
            for layer in range(radius+1):
                r=radius-layer
                yy=roof_y+layer
                for dx in range(-r,r+1):
                    for dz in range(-r,r+1):
                        if dx*dx+dz*dz<=r*r:
                            self.put(cx+dx,yy,cz+dz,roof)
            self.put(cx,roof_y+radius+1,cz,style['accent'])
            self.put(cx,roof_y+radius+2,cz,'minecraft:lightning_rod',{'facing':'up','waterlogged':'false'})

        # Low, continuous roof coping; no cap block is allowed outside the building footprint.
        for x in range(x1, x2 + 1):
            self.put(x, roof_y, z1, style['trim'])
            self.put(x, roof_y, z2, style['trim'])
        for z in range(z1 + 1, z2):
            self.put(x1, roof_y, z, style['trim'])
            self.put(x2, roof_y, z, style['trim'])

    def add_architecture_details(self,x1,z1,x2,z2,base_y,floors,shape,style,index):
        door_x=(x1+x2)//2
        stairs=self.style_stairs(style); slab=self.style_slab(style)
        # Monumental entrance: paired piers, framed lintel and a two-block door.
        for dx in (-1,1):
            for yy in range(base_y+1,base_y+4): self.put(door_x+dx,yy,z2,style['trim'])
        self.put(door_x,base_y+3,z2,style['trim'])
        self.put(door_x,base_y+1,z2,'minecraft:dark_oak_door',
                 {'facing':'south','half':'lower','hinge':'left','open':'false','powered':'false'})
        self.put(door_x,base_y+2,z2,'minecraft:dark_oak_door',
                 {'facing':'south','half':'upper','hinge':'left','open':'false','powered':'false'})
        # Entrance steps rise toward the doorway (north), and their lowest
        # blocks start at the actual outside terrain height instead of floating
        # several blocks above the pavement.
        outside_ground = self.height_map[door_x][min(D - 1, z2 + 1)]
        step_count = max(0, min(3, base_y - outside_ground))
        for n in range(step_count):
            zz = z2 + step_count - n
            yy = outside_ground + 1 + n
            local_ground = self.height_map[door_x][zz]
            for support_y in range(local_ground + 1, yy):
                self.put(door_x, support_y, zz, style['trim'])
            self.stair(door_x, yy, zz, stairs, 'north')
        # Tall pilasters give the façade depth and create a rhythm unique to each lot.
        spacing=3+(index%3)
        for x in range(x1+1,x2,spacing):
            for yy in range(base_y+1,base_y+floors*4):
                if (yy-base_y)%4 in (0,1): self.put(x,yy,z2,style['trim'])
        # Small, backed windows: the v12.8 paired 2x2 transparent openings
        # made intact façades read like broken walls. Each window is now one
        # full glass block, separated by wide masonry piers, with an opaque
        # interior backing so it reads as a dark inset instead of a hole.
        for level in range(floors):
            fy=base_y+level*4
            offset=(index+level)%4
            for wx in range(x1+3+offset,x2-1,6):
                if abs(wx-door_x)<=1: continue
                wy=fy+2
                self.put(wx,wy,z2,style['glass'])
                self.put(wx,wy,z2-1,style['wall'])
                self.slab(wx,fy+3,z2,slab,'top')
                self.put(wx-1,wy,z2+1,'minecraft:dark_oak_trapdoor',
                         {'facing':'south','half':'bottom','open':'false','powered':'false','waterlogged':'false'})
            # One-block inset windows on the right facade; masonry backs each one.
            for wz in range(z1+3+offset,z2-1,6):
                wy=fy+2
                self.put(x2,wy,wz,style['glass'])
                self.put(x2-1,wy,wz,style['wall'])
                self.slab(x2,fy+3,wz,slab,'top')

        # Controlled facade details: one coherent feature per building, all structurally anchored.
        motif=(index*7+self.variant*3)%4
        if floors>=2 and motif==0:
            # Two-storey bay window with masonry cheeks and posts reaching the pavement.
            bx=max(x1+2,min(x2-3,x1+2+(index%max(1,x2-x1-4))))
            bay_z=z2+1
            for post_x in (bx,bx+1):
                ground=self.height_map[post_x][bay_z]
                self.add_support_column(post_x,bay_z,base_y+1,style['trim'],ground)            for yy in range(base_y+2,base_y+4):
                self.put(bx,yy,bay_z,style['glass'])
                self.put(bx+1,yy,bay_z,style['glass'])
            self.slab(bx,base_y+1,bay_z,slab,'top')
            self.slab(bx+1,base_y+1,bay_z,slab,'top')
            self.slab(bx,base_y+4,bay_z,slab,'top')
            self.slab(bx+1,base_y+4,bay_z,slab,'top')
            self.put(bx-1,base_y+2,bay_z,style['trim'])
            self.put(bx+2,base_y+2,bay_z,style['trim'])
        elif floors>=2 and motif==1:
            # Exterior fire escape, kept outside the facade and tied to continuous piers.
            escape_sides = [('west', x1 - 1, x1 - 2, x1),
                            ('east', x2 + 1, x2 + 2, x2)]
            chosen = None
            for side_name, stair_x, pier_x, wall_x in escape_sides:
                if not (2 <= pier_x < W - 2 and 2 <= stair_x < W - 2):
                    continue
                blocked = False
                for other in self.buildings:
                    ox1, oz1, ox2, oz2, *_rest = other
                    if other[-1] == index:
                        continue
                    z_overlap = not (z2 < oz1 - 1 or z2 - 5 > oz2 + 1)
                    x_overlap = (stair_x in range(ox1 - 1, ox2 + 2) or
                                 pier_x in range(ox1 - 1, ox2 + 2))
                    if z_overlap and x_overlap:
                        blocked = True; break
                if not blocked:
                    chosen = (side_name, stair_x, pier_x, wall_x)
                    break
            if chosen is not None:
                side_name, stair_x, pier_x, wall_x = chosen
                for level in range(1,floors):
                    yy=base_y+level*4-1
                    landing_z=z2-2-level
                    landing_ground=self.height_map[pier_x][landing_z]
                    self.add_support_column(pier_x, landing_z, yy, style['trim'], landing_ground)
                    self.slab(pier_x,yy,landing_z,slab)
                    self.put(stair_x,yy-1,landing_z,style['trim'])
                    self.slab(stair_x,yy,landing_z,slab)
                    self.put(stair_x,yy+1,landing_z,'minecraft:iron_bars')
                    for n in range(3):
                        step_y = yy - 3 + n
                        step_z = landing_z + 3 - n
                        ground_y = self.height_map[pier_x][step_z]
                        if step_y <= ground_y:
                            continue
                        self.add_support_column(pier_x, step_z, step_y, style['trim'], ground_y)
                        self.put(stair_x, step_y - 1, step_z, style['trim'])
                        if self.stair(stair_x, step_y, step_z, stairs, 'north'):
                            self.external_stair_specs.append((stair_x, step_y, step_z, stairs, 'north', ground_y))
                        else:
                            raise RuntimeError(f'Could not place supported fire-escape stair at {(stair_x,step_y,step_z)}')
                    self.put(wall_x, yy, landing_z, style['trim'])
        elif motif==2:
            # Full supported shop canopy instead of disconnected floating slab strips.
            canopy_z=z2+1
            post_xs=(x1+2,x2-2)
            for post_x in post_xs:
                ground=self.height_map[post_x][canopy_z]
                self.add_support_column(post_x,canopy_z,base_y+3,style['trim'],ground)
            for xx in range(x1+2,x2-1):
                self.put(xx,base_y+3,canopy_z,style['trim'])
                self.slab(xx,base_y+4,canopy_z,slab,'top')
            for post_x in post_xs:
                self.put(post_x,base_y+5,canopy_z,'minecraft:dark_oak_fence')
        else:
            # Restrained stone buttresses: attached to the facade, never floating beyond it.
            for bx in (x1+1,x2-1):
                for yy in range(base_y+1,base_y+floors*4):
                    if (yy-base_y)%4 in (0,1):
                        self.put(bx,yy,z2,style['trim'])

        # Balconies are deliberately rare; every projection is supported from terrain.
        if floors>=2 and index%5==1:
            self.add_balcony(x1,z1,x2,z2,base_y+5,style,base_y,'front')

        # Distinctive landmarks by building family.
        cx,cz=(x1+x2)//2,(z1+z2)//2
        roof_y=base_y+floors*4
        if shape in ('guildhall','watchhouse'):
            # The roof-family access hut already supplies the vertical landmark.
            self.put(cx,roof_y+1,cz,style['accent'])
        elif shape=='chapel':
            # A narrow bell-cote and cross-like roof finial.
            self.put(cx,roof_y+1,cz,style['trim'])
            self.put(cx,roof_y+2,cz,style['trim'])
            self.put(cx,roof_y+3,cz,'minecraft:lightning_rod',{'facing':'up','waterlogged':'false'})
        elif shape=='foundry':
            # Two short 2x2 exhaust stacks, capped and fully seated on the roof.
            for tx in (x1+2,x2-3):
                tz=z1+2
                for yy in range(1,4):
                    for dx in range(2):
                        for dz in range(2):
                            self.put(tx+dx,roof_y+yy,tz+dz,style['wall'] if yy<3 else style['trim'])
                for dx in range(2):
                    for dz in range(2): self.slab(tx+dx,roof_y+4,tz+dz,slab,'top')
        elif shape=='waterworks':
            for dx,dz in [(-2,0),(2,0),(0,-2),(0,2)]:
                self.put(cx+dx,roof_y+1,cz+dz,style['trim'])
            self.put(cx,roof_y+1,cz,style['accent'])
        elif shape=='observatory':
            self.put(cx,roof_y+1,cz,style['accent'])
            for dx,dz in [(-3,0),(3,0),(0,-3),(0,3)]:
                self.put(cx+dx,roof_y,cz+dz,style['trim'])

    def building(self,spec):
        x1,z1,x2,z2,base_y,floors,shape,style,category,index=spec
        door_x=(x1+x2)//2
        floor_block=style.get('floor',self.theme['pavement'])
        shaft = self.stairwell_bounds(x1, z1)
        for level in range(floors):
            inset=1 if (level==2 and shape in ('corner_mansion','observatory','courtyard','guildhall')) else 0
            ax1,az1,ax2,az2=x1+inset,z1+inset,x2-inset,z2-inset
            floor_y=base_y+level*4
            opening = shaft if level > 0 else None
            self.draw_floor_plate(ax1,az1,ax2,az2,floor_y,floor_block,shape,level,opening)
            self.draw_walls(ax1,az1,ax2,az2,floor_y+1,floor_y+3,style,shape,level,door_x)
            # Structural corner beams stay outside the stair shaft.
            for bx,bz in [(ax1+1,az1+1),(ax2-1,az1+1),(ax1+1,az2-1),(ax2-1,az2-1)]:
                if not self.in_stairwell(bx,bz,shaft):
                    self.put(bx,floor_y+1,bz,style['trim'])
                    self.put(bx,floor_y+2,bz,style['trim'])
            if shape=='courtyard':
                for px,pz in [(ax1+2,az1+2),(ax2-2,az1+2),(ax1+2,az2-2),(ax2-2,az2-2)]:
                    self.put(px,floor_y+1,pz,style['trim'])
                    self.put(px,floor_y+2,pz,style['trim'])

        # Connected, alternating interior flights replace the old sideways
        # staircase that had no matching floor holes.
        self.draw_internal_stairwell(x1,z1,x2,z2,base_y,floors,style)

        roof_y=base_y+floors*4
        # Continuous structural roof deck under the decorative roof profile.
        # v12.6 left gaps between sawtooth ridges / around domes / inside courts.
        for rx in range(x1,x2+1):
            for rz in range(z1,z2+1):
                self.put(rx,roof_y,rz,style['roof'])
        self.add_roof(x1,z1,x2,z2,roof_y,style,shape,index)
        self.add_architecture_details(x1,z1,x2,z2,base_y,floors,shape,style,index)

        # Functional interior dressing stays inside the building footprint.
        props=style.get('props',[])
        positions=[(x1+2,z1+2),(x2-2,z1+2),(x1+2,z2-3),(x2-2,z2-3)]
        shaft = self.stairwell_bounds(x1, z1)
        for i,(px,pz) in enumerate(positions):
            if i<len(props) and not self.in_stairwell(px,pz,shaft):
                self.put(px,base_y+1,pz,props[(i+index)%len(props)])
        if shape in ('market_hall','guildhall'):
            # Recessed display counter inside the entrance line; no repeated floating rails.
            for x in range(x1+2,x2-1,2):
                self.put(x,base_y+1,z2-1,style['trim'])
            self.put(door_x,base_y+1,z2-2,'minecraft:barrel')
        if shape=='foundry':
            cx=(x1+x2)//2
            self.put(cx,base_y+1,z1+2,'minecraft:blast_furnace',{'facing':'south'})
            self.put(cx+1,base_y+1,z1+2,'minecraft:anvil')
        if shape=='chapel':
            cx=(x1+x2)//2
            for xx in (cx-2,cx+2):
                self.put(xx,base_y+1,z1+2,'minecraft:candle',{'candles':'2','lit':'false','waterlogged':'false'})

        # One searchable chest in every distinct building.
        chest_x=x2-2; chest_z=z2-2
        self.put(chest_x,base_y,chest_z,floor_block)
        self.chest(chest_x,base_y+1,chest_z,f'veilbound:chests/city/{category}')

        # Collapse debris follows a wall line and stays low, so ruins look intentional.
        for side in ('left','right'):
            px=x1-1 if side=='left' else x2+1
            pz=z2-2
            if 1<=px<W-1:
                ground=self.height_map[px][pz]
                self.put(px,ground+1,pz,self.theme['rubble'],chance=0.72)
                neighbor_x=px+1 if px<126 else px-1
                neighbor_ground=self.height_map[neighbor_x][pz]
                self.put(neighbor_x,neighbor_ground+1,pz,self.theme['rock'],chance=0.58)
                if index%2==0 and (px,ground+1,pz) in self.blocks:
                    self.put(px,ground+2,pz+1,self.theme['rubble'],chance=0.22)

    def central_landmark(self):
        cx=cz=64
        base=self.height_map[cx][cz]
        # Circular forum with concentric paving bands and visible seams.
        for x in range(cx-12,cx+13):
            for z in range(cz-12,cz+13):
                dx,dz=x-cx,z-cz; r2=dx*dx+dz*dz
                if r2<=12*12:
                    radius=int(r2**0.5)
                    if radius>=10: block=self.theme['curb']
                    elif radius>=7: block=self.theme['road_alt'] if (x+z)%3 else self.theme['road']
                    elif radius>=4: block=self.theme['plaza'] if (x-z)%4 else self.theme['pavement']
                    else: block=self.theme['trim'] if (x+z)%2 else self.theme['plaza']
                    self.put(x,base,z,block)
        # Broken low ring walls leave several obvious entrances.
        for r,y,block in [(8,base+1,self.theme['trim']),(6,base+2,self.theme['road_alt'])]:
            for x in range(cx-r,cx+r+1):
                for z in range(cz-r,cz+r+1):
                    if abs(x-cx)==r or abs(z-cz)==r:
                        if (x+z+self.variant)%7 not in (0,1): self.put(x,y,z,block)
        # Four stepped dais arms converge on an exposed resonant core.
        for dx,dz in [(-1,0),(1,0),(0,-1),(0,1)]:
            for step in range(1,6):
                px=cx+dx*step; pz=cz+dz*step
                self.slab(px,base+1,pz,self.style_slab(self.theme['styles'][0]),'top')
        for y,block in [(base+1,'minecraft:amethyst_block'),(base+2,'minecraft:crying_obsidian'),
                        (base+3,'minecraft:amethyst_block'),(base+4,self.theme['trim'])]:
            self.put(cx,y,cz,block)
        self.put(cx,base+5,cz,'minecraft:lightning_rod',{'facing':'up','waterlogged':'false'})
        # Four unequal broken obelisks frame the square without becoming random pillars.
        for dx,dz,height in [(-9,-4,7),(-4,9,5),(9,4,9),(4,-9,6)]:
            ox, oz = cx + dx, cz + dz
            # A continuous core carries the cap and prevents the broken-obelisk
            # decoration from becoming a stack of isolated floating blocks.
            for yy in range(1,height):
                self.put(ox,base+yy,oz,self.theme['trim'] if yy%3 else self.theme['wall'])
            self.put(ox,base+height,oz,self.theme['light'],{'hanging':'false','waterlogged':'false'})
        self.chest(cx+3,base+1,cz+3,'veilbound:chests/city/vault')

    def minor_ruin_sites(self):
        # Twelve distinct points of interest replace filler buildings and carry
        # exploration loot. Each has a different silhouette and a clear purpose.
        candidates=[(14,39,'market'),(39,10,'archives'),(10,15,'residential'),
                    (85,10,'observatory'),(116,37,'workshop'),(110,8,'market'),
                    (12,112,'residential'),(40,120,'workshop'),(11,83,'archives'),
                    (88,119,'observatory'),(117,88,'market'),(115,113,'workshop')]
        placed=[]
        for site_index,(sx,sz,kind) in enumerate(candidates):
            found=None
            for radius in range(0,10):
                for dx in range(-radius,radius+1):
                    for dz in range(-radius,radius+1):
                        if max(abs(dx),abs(dz))!=radius: continue
                        x,z=sx+dx,sz+dz
                        if not (3<=x<W-3 and 3<=z<D-3): continue
                        if self.road_kind(x,z) is not None or self.inside_building(x,z): continue
                        if (x-64)**2+(z-64)**2<15*15: continue
                        if any((x-px)**2+(z-pz)**2<9*9 for px,pz in placed): continue
                        found=(x,z); break
                    if found: break
                if found: break
            if not found: continue
            x,z=found; y=self.height_map[x][z]; placed.append(found); self.poi_positions.append(found)
            typ=site_index%6
            if typ==0:
                # Broken monumental gate with one fallen lintel.
                for dx in (-3,3):
                    for yy in range(1,5): self.put(x+dx,y+yy,z,self.theme['trim'] if yy%2 else self.theme['wall'])
                for dx in (-2,-1,0,1,2): self.put(x+dx,y+5,z,self.theme['trim'])
                gate_debris_x, gate_debris_z = x + 2, z + 1
                self.add_support_column(gate_debris_x, gate_debris_z, y + 4,
                                        self.theme['trim'], self.height_map[gate_debris_x][gate_debris_z])
                self.put(gate_debris_x,y+4,gate_debris_z,self.theme['rubble'])
            elif typ==1:
                # Merchant's canopy and display counter.
                for dx in (-2,2):
                    self.put(x+dx,y+1,z,self.theme['trim'])
                    self.put(x+dx,y+2,z,self.theme['trim'])
                    self.put(x+dx,y+3,z,'minecraft:dark_oak_fence')
                for dx in range(-2,3): self.slab(x+dx,y+4,z,'minecraft:dark_oak_slab','top')
                self.put(x,y+1,z+1,'minecraft:barrel')
                self.put(x+1,y+1,z+1,'minecraft:composter')
            elif typ==2:
                # Small memorial shrine with stepped plinth and lantern crown.
                for dx,dz in [(-2,-2),(-2,2),(2,-2),(2,2)]:
                    self.put(x+dx,y+1,z+dz,self.theme['trim'])
                    self.put(x+dx,y+2,z+dz,self.theme['wall'])
                for dx in range(-2,3):
                    for dz in range(-2,3):
                        if abs(dx)==2 or abs(dz)==2: self.slab(x+dx,y+3,z+dz,self.style_slab(self.theme['styles'][0]),'top')
                self.put(x,y+1,z,self.theme['accent']); self.put(x,y+2,z,self.theme['light'],{'hanging':'false','waterlogged':'false'})
            elif typ==3:
                # Compact, damaged watch post with a broken upper platform.
                for dx,dz in [(-1,-1),(-1,1),(1,-1),(1,1)]:
                    for yy in range(1,6): self.put(x+dx,y+yy,z+dz,self.theme['trim'] if yy in (1,5) else self.theme['wall'])
                for dx in (-2,-1,0,1,2):
                    self.slab(x+dx,y+6,z,self.style_slab(self.theme['styles'][0]),'top')
                for dx in (-2,2):
                    self.add_support_column(x+dx,z,y+6,self.theme['trim'],self.height_map[x+dx][z])
                self.put(x,y+7,z,self.theme['light'],{'hanging':'false','waterlogged':'false'})
            elif typ==4:
                # Dry fountain basin, split into broken quadrants.
                for dx in range(-3,4):
                    for dz in range(-3,4):
                        if abs(dx)==3 or abs(dz)==3: self.put(x+dx,y+1,z+dz,self.theme['curb'])
                self.put(x,y+1,z,self.theme['accent']); self.put(x,y+2,z,self.theme['trim'])
            else:
                # Ruined signal/pump station: buttresses, pipe and a copper cap.
                for dx,dz in [(-2,0),(2,0),(0,-2),(0,2)]: self.put(x+dx,y+1,z+dz,self.theme['trim'])
                self.put(x,y+1,z,'minecraft:cauldron')
                self.put(x,y+2,z,self.theme['trim'])
                self.put(x,y+3,z,'minecraft:lightning_rod',{'facing':'up','waterlogged':'false'})
            chest_x=x+1; chest_z=z+1
            self.put(chest_x,y,chest_z,self.theme['pavement'])
            self.chest(chest_x,y+1,chest_z,f'veilbound:chests/city/{kind}')
        if len(placed)<12:
            raise RuntimeError(f'Could only place {len(placed)}/12 city POI caches')


    def inside_building(self,x,z):
        return any(x1-1 <= x <= x2+1 and z1-1 <= z <= z2+1
                   for x1,z1,x2,z2,*_ in self.buildings)

    def add_tree(self,x,z):
        if not (3 <= x < W-3 and 3 <= z < D-3) or self.inside_building(x,z):
            return
        y=self.height_map[x][z]
        # A low, wind-broken dead tree with a clear silhouette, not a random block pillar.
        for n in range(4):
            self.put(x,y+1+n,z,'minecraft:stripped_spruce_log',{'axis':'y'})
        for dx,dz,dy in [(-2,0,2),(2,0,3),(0,-2,2),(0,2,3),(-1,1,4),(1,-1,4)]:
            self.put(x+dx,y+dy,z+dz,'minecraft:stripped_spruce_log',{'axis':'x' if dx else 'z'})
        for dx,dz in [(-3,0),(3,0),(0,-3),(0,3)]:
            self.put(x+dx,y+1,z+dz,'minecraft:dead_bush')

    def add_rubble_cluster(self,x,z):
        if not (2 <= x < W-2 and 2 <= z < D-2):
            return
        if self.inside_building(x,z) or self.road_kind(x,z) is not None:
            return
        cells=[(0,0),(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1)]
        for i,(dx,dz) in enumerate(cells):
            px,pz=x+dx,z+dz
            if not (1<=px<W-1 and 1<=pz<D-1):
                continue
            if self.rng.random() < 0.55:
                block=self.theme['rubble'] if i%2 else self.theme['rock']
                ground=self.height_map[px][pz]
                self.put(px,ground+1,pz,block)
        # A second broken block may only sit on a real first block at the same cell.
        px,pz=x+1,z
        ground=self.height_map[px][pz]
        if (px,ground+1,pz) in self.blocks:
            self.put(px,ground+2,pz,self.theme['rubble'],chance=0.18)

    def add_landscape_features(self):
        # Quiet pocket gardens interrupt dense masonry and make districts readable.
        gardens=[(12,38),(41,12),(87,37),(117,13),(12,90),(42,116),(88,91),(116,116)]
        for x,z in gardens:
            if self.road_kind(x,z) is None and not self.inside_building(x,z):
                y=self.height_map[x][z]
                for dx in range(-3,4):
                    for dz in range(-3,4):
                        if dx*dx+dz*dz<=10:
                            self.put(x+dx,y,z+dz,'minecraft:moss_block' if (dx+dz)%3 else self.theme['ground'])
                self.add_tree(x,z)
                lamp_candidates = [(x+1,z),(x-1,z),(x,z+1),(x,z-1)]
                lamp_pos = None
                for lx,lz in lamp_candidates:
                    if not (2 <= lx < W-2 and 2 <= lz < D-2):
                        continue
                    if self.inside_building(lx,lz) or self.road_kind(lx,lz) is not None:
                        continue
                    if any(sx == lx and sz == lz and ground < y+2 < top
                           for sx,sz,top,ground,_mat in self.support_columns):
                        continue
                    if (lx,y+1,lz) in self.protected_supports or (lx,y+2,lz) in self.protected_supports:
                        continue
                    lamp_pos = (lx,lz); break
                if lamp_pos is not None:
                    lx,lz = lamp_pos
                    lamp_ground = self.height_map[lx][lz]
                    self.put(lx,lamp_ground+1,lz,'minecraft:stone_brick_wall')
                    self.put(lx,lamp_ground+2,lz,self.theme['light'],{'hanging':'false','waterlogged':'false'})
        # Fallen masonry and broken wall sections are broad, low, and placed
        # against terrain contours rather than as isolated vertical cubes.
        debris=[(8,27),(31,51),(50,9),(77,31),(110,47),(8,111),(31,78),(49,119),
                (78,111),(111,86),(118,32),(13,78),(96,8),(26,118)]
        for x,z in debris:
            if self.road_kind(x,z) is not None or self.inside_building(x,z): continue
            for dx,dz in [(0,0),(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(2,0)]:
                px,pz=x+dx,z+dz
                if not (1<=px<W-1 and 1<=pz<D-1):
                    continue
                ground=self.height_map[px][pz]
                self.put(px,ground+1,pz,self.theme['rubble'] if (dx+dz)%2 else self.theme['rock'],chance=0.68)
            px,pz=x+1,z
            ground=self.height_map[px][pz]
            if (x+z)%2==0 and (px,ground+1,pz) in self.blocks:
                self.put(px,ground+2,pz,self.theme['rubble'],chance=0.2)

    def add_start_jigsaw(self):
        # Surface-projected anchor at logical (64,64), output coordinate (96,96).
        nbt=[
            ('id',STRING,'minecraft:jigsaw'),
            ('name',STRING,'veilbound:city_anchor'),
            ('target',STRING,'minecraft:empty'),
            ('pool',STRING,'minecraft:empty'),
            ('final_state',STRING,'minecraft:polished_andesite'),
            ('joint',STRING,'rollable'),
        ]
        self.put(64,ANCHOR_Y,64,'minecraft:jigsaw',{'orientation':'north_up'},nbt)

    def clear_air(self):
        limits={}
        def include(x,z,top):
            if 0<=x<W and 0<=z<D:
                limits[(x,z)]=max(limits.get((x,z),0),min(H-1,top))
        for x1,z1,x2,z2,base_y,floors,*_ in self.buildings:
            top=base_y+floors*4+14
            for x in range(max(0,x1-3),min(W,x2+4)):
                for z in range(max(0,z1-3),min(D,z2+4)):
                    include(x,z,top)
        for x in range(W):
            for z in range(D):
                dist,kind,width,along,seg=self.road_metrics(x,z)
                if dist<=width+2.5: include(x,z,self.height_map[x][z]+12)
                if (x-64)**2+(z-64)**2<=14*14: include(x,z,self.height_map[x][z]+20)
        for px,pz in self.poi_positions:
            for dx in range(-4,5):
                for dz in range(-4,5):
                    x,z=px+dx,pz+dz
                    if 0<=x<W and 0<=z<D:
                        include(x,z,self.height_map[x][z]+11)
        air=self.state('minecraft:air')
        for (x,z),top in limits.items():
            for y in range(self.height_map[x][z]+1,top+1):
                if (x,y,z) not in self.blocks:
                    self.blocks[(x,y,z)]=(air,None)

    def validate_building_enclosures(self):
        """Fail generation if any building has a floor, wall or roof-shell air gap."""
        names=[]
        for entry in self.palette:
            names.append(next(value for key,tag,value in entry if key == 'Name'))
        checked=0
        for spec in self.buildings:
            x1,z1,x2,z2,base_y,floors,shape,style,category,index=spec
            def name_at(x,y,z):
                cell=self.blocks.get((x,y,z))
                return names[cell[0]] if cell is not None else 'minecraft:air'
            # Continuous interior floor at every story.
            for level in range(floors):
                inset=1 if (level==2 and shape in ('corner_mansion','observatory','courtyard','guildhall')) else 0
                ax1,az1,ax2,az2=x1+inset,z1+inset,x2-inset,z2-inset
                fy=base_y+level*4
                shaft = self.stairwell_bounds(x1, z1)
                for x in range(ax1,ax2+1):
                    for z in range(az1,az2+1):
                        if level > 0 and self.in_stairwell(x,z,shaft):
                            landing_z = shaft[2] if (level - 1) % 2 == 0 else shaft[3]
                            landing_x = shaft[0] if (level - 1) % 2 == 0 else shaft[1]
                            landing_block = (x == landing_x and z == landing_z)
                            current_name = name_at(x,fy,z)
                            if landing_block:
                                if current_name != self.style_stairs(style):
                                    raise RuntimeError(f'Building {index}: stairwell landing step missing at ({x},{fy},{z})')
                            elif current_name != 'minecraft:air':
                                raise RuntimeError(f'Building {index}: stairwell opening blocked at ({x},{fy},{z})')
                        elif name_at(x,fy,z)=='minecraft:air':
                            raise RuntimeError(f'Building {index}: floor gap at ({x},{fy},{z})')
                # Perimeter walls are closed by stone, trim, glass or the real entrance door.
                for y in range(fy+1,fy+4):
                    for x in range(ax1,ax2+1):
                        for z in (az1,az2):
                            block=name_at(x,y,z)
                            if block=='minecraft:air':
                                raise RuntimeError(f'Building {index}: front/back wall gap at ({x},{y},{z})')
                    for z in range(az1+1,az2):
                        for x in (ax1,ax2):
                            if name_at(x,y,z)=='minecraft:air':
                                raise RuntimeError(f'Building {index}: side wall gap at ({x},{y},{z})')
            # Verify each stairwell transition: one lane per flight, four connected steps,
            # with alternating north/south direction and a clear upper landing.
            shaft = self.stairwell_bounds(x1, z1)
            sx1, sx2, sz1, sz2 = shaft
            stairs_name = self.style_stairs(style)
            for level in range(floors - 1):
                fy = base_y + level * 4
                if level % 2 == 0:
                    z_path = list(range(sz2, sz1 - 1, -1)); expected_facing = 'north'; lane_x = sx1; unused_x = sx2
                else:
                    z_path = list(range(sz1, sz2 + 1)); expected_facing = 'south'; lane_x = sx2; unused_x = sx1
                for step, z in enumerate(z_path):
                    y = fy + 1 + step
                    cell = self.blocks.get((lane_x,y,z))
                    if cell is None:
                        raise RuntimeError(f'Building {index}: missing stair at ({lane_x},{y},{z})')
                    entry = self.palette[cell[0]]
                    block_name = next(v for k,t,v in entry if k == 'Name')
                    props_entry = next((v for k,t,v in entry if k == 'Properties'), [])
                    state_props = {k:v for k,t,v in props_entry}
                    if block_name != stairs_name or state_props.get('facing') != expected_facing:
                        raise RuntimeError(f'Building {index}: wrong stair material/orientation at ({lane_x},{y},{z})')
                    other_cell = self.blocks.get((unused_x,y,z))
                    if other_cell is not None:
                        other_name = next(v for k,t,v in self.palette[other_cell[0]] if k == 'Name')
                        if other_name.endswith('_stairs'):
                            raise RuntimeError(f'Building {index}: duplicate parallel stair lane at ({unused_x},{y},{z})')

            # The continuous deck is the weather seal beneath each roof profile.
            roof_y=base_y+floors*4
            for x in range(x1,x2+1):
                for z in range(z1,z2+1):
                    if name_at(x,roof_y,z)=='minecraft:air':
                        raise RuntimeError(f'Building {index}: roof deck gap at ({x},{roof_y},{z})')
            # Gable end walls must close the triangular sky openings left by roof slopes.
            roof_kind={'rowhouse':0,'tenement':0,'chapel':0,'corner_mansion':1,
                       'courtyard':2,'foundry':3,'market_hall':3,
                       'observatory':4,'waterworks':4,'watchhouse':1,'guildhall':1}.get(shape,(index+self.variant)%5)
            if roof_kind==0:
                roof_name=style['roof']
                if index%2:
                    half=max(2,(z2-z1)//2)
                    for z in range(z1,z2+1):
                        rise=min(z-z1,z2-z)
                        top_y=roof_y+1+rise
                        for x in range(x1+1,x2):
                            if name_at(x,top_y,z)!=roof_name:
                                raise RuntimeError(f'Building {index}: missing continuous gable roof skin at ({x},{top_y},{z})')
                    for end_x in (x1,x2):
                        for z in range(z1,z2+1):
                            rise=min(z-z1,z2-z)
                            top_y=roof_y+1+rise
                            for yy in range(roof_y+1,top_y+1):
                                if name_at(end_x,yy,z)=='minecraft:air':
                                    raise RuntimeError(f'Building {index}: open gable end at ({end_x},{yy},{z})')
                else:
                    half=max(2,(x2-x1)//2)
                    for x in range(x1,x2+1):
                        rise=min(x-x1,x2-x)
                        top_y=roof_y+1+rise
                        for z in range(z1+1,z2):
                            if name_at(x,top_y,z)!=roof_name:
                                raise RuntimeError(f'Building {index}: missing continuous gable roof skin at ({x},{top_y},{z})')
                    for end_z in (z1,z2):
                        for x in range(x1,x2+1):
                            rise=min(x-x1,x2-x)
                            top_y=roof_y+1+rise
                            for yy in range(roof_y+1,top_y+1):
                                if name_at(x,yy,end_z)=='minecraft:air':
                                    raise RuntimeError(f'Building {index}: open gable end at ({x},{yy},{end_z})')
            # Doors must occupy both vertical halves; no facade-wide opening is permitted.
            door_x=(x1+x2)//2
            if name_at(door_x,base_y+1,z2)!='minecraft:dark_oak_door' or name_at(door_x,base_y+2,z2)!='minecraft:dark_oak_door':
                raise RuntimeError(f'Building {index}: front entrance door is incomplete')
            checked+=1
        print(f'Building enclosure validation: {checked}/{len(self.buildings)} intact buildings, 0 unintended floor/wall/roof gaps')

    def validate_architecture_supports(self):
        """Reject hanging balconies, fences, stairs and ornaments without a real anchor."""
        names = [next(value for key, tag, value in entry if key == 'Name')
                 for entry in self.palette]
        props = []
        for entry in self.palette:
            p = next((value for key, tag, value in entry if key == 'Properties'), [])
            props.append({key: value for key, tag, value in p})

        solid_exceptions = {
            'minecraft:air', 'minecraft:water', 'minecraft:lava',
            'minecraft:chain', 'minecraft:iron_bars', 'minecraft:dark_oak_fence',
            'minecraft:oak_fence', 'minecraft:spruce_fence', 'minecraft:glass_pane',
            'minecraft:lantern', 'minecraft:soul_lantern'
        }
        checked = {'rails': 0, 'rods': 0, 'lights': 0, 'chains': 0, 'support_columns': 0, 'fire_escape_steps': 0}
        for (x, y, z), (state, _nbt) in self.blocks.items():
            name = names[state]
            state_props = props[state]
            below = self.blocks.get((x, y - 1, z))
            above = self.blocks.get((x, y + 1, z))
            below_name = names[below[0]] if below else 'minecraft:air'
            above_name = names[above[0]] if above else 'minecraft:air'

            if name in ('minecraft:iron_bars', 'minecraft:dark_oak_fence'):
                if below_name in solid_exceptions:
                    raise RuntimeError(f'Unsupported railing at {(x,y,z)}: below={below_name}')
                checked['rails'] += 1
            elif name == 'minecraft:lightning_rod':
                if below_name in solid_exceptions:
                    raise RuntimeError(f'Unsupported lightning rod at {(x,y,z)}: below={below_name}')
                checked['rods'] += 1
            elif name in ('minecraft:lantern', 'minecraft:soul_lantern'):
                hanging = state_props.get('hanging') == 'true'
                anchor = above_name if hanging else below_name
                if anchor in solid_exceptions:
                    raise RuntimeError(f'Unsupported lantern at {(x,y,z)}: anchor={anchor}, hanging={hanging}')
                checked['lights'] += 1
            elif name == 'minecraft:chain':
                if below_name == 'minecraft:air' and above_name == 'minecraft:air':
                    raise RuntimeError(f'Unanchored chain at {(x,y,z)}')
                checked['chains'] += 1

        for x, z, top_y, ground_y, material in self.support_columns:
            for yy in range(max(ground_y + 1, 1), top_y):
                cell = self.blocks.get((x, yy, z))
                actual = names[cell[0]] if cell else 'minecraft:air'
                if actual in solid_exceptions:
                    raise RuntimeError(f'Broken support pier at {(x,yy,z)}: got non-support block {actual}')
                checked['support_columns'] += 1

        stair_names = set()
        for x, y, z, expected_block, expected_facing, ground_y in self.external_stair_specs:
            cell = self.blocks.get((x, y, z))
            if cell is None:
                raise RuntimeError(f'Missing fire-escape stair at {(x,y,z)}')
            entry = self.palette[cell[0]]
            actual_name = next(v for k,t,v in entry if k == 'Name')
            p = next((v for k,t,v in entry if k == 'Properties'), [])
            actual_props = {k:v for k,t,v in p}
            if actual_name != expected_block or actual_props.get('facing') != expected_facing:
                raise RuntimeError(f'Wrong fire-escape stair orientation at {(x,y,z)}: {actual_name} {actual_props}')
            below = self.blocks.get((x, y - 1, z))
            below_name = names[below[0]] if below else 'minecraft:air'
            if y - 1 > ground_y and below_name in solid_exceptions:
                raise RuntimeError(f'Fire-escape step lost its pier at {(x,y,z)}: below={below_name}')
            checked['fire_escape_steps'] += 1

        total = sum(checked.values())
        print('Architecture support validation: ' + ', '.join(f'{k}={v}' for k,v in checked.items())
              + f'; {total} supported fittings checked')

    def build(self):
        self.make_height_map()
        self.building_plots()
        self.build_terrain()
        self.build_roads()
        for spec in self.buildings:
            self.building(spec)
        self.validate_building_enclosures()
        self.central_landmark()
        self.minor_ruin_sites()
        self.add_landscape_features()
        self.add_start_jigsaw()
        self.validate_architecture_supports()
        chest_positions=[]
        for pos,cell in self.blocks.items():
            name=next(value for key,tag,value in self.palette[cell[0]] if key=='Name')
            if name=='minecraft:chest': chest_positions.append(pos)
        if len(chest_positions)!=41 or len(set(chest_positions))!=41:
            raise RuntimeError(f'City variant {self.variant}: expected 41 real unique loot chests, found {len(chest_positions)}')
        if self.protected_chests != set(chest_positions):
            raise RuntimeError(f'City variant {self.variant}: protected chest registry differs from real placed chests')
        self.clear_air()
        return self.write(OUT / f'ruined_city_{self.variant}.nbt')

    def validate_expanded_buildings(self, expanded):
        """Validate the serialized 3:2 block layout, not only the logical plan.

        The pre-write check catches missing logical cells. This second check
        catches omissions introduced while expanding logical blocks into NBT.
        Every floor, all four wall runs (including window and door cells), and
        the complete roof deck must remain non-air after scaling.
        """
        names = [next(value for key, tag, value in entry if key == 'Name')
                 for entry in self.palette]
        placed = {}
        placed_state_ids = {}
        state_properties = []
        for palette_entry in self.palette:
            props = next((value for key, tag, value in palette_entry if key == 'Properties'), [])
            state_properties.append({key: value for key, tag, value in props})
        for x, y, z, state, _nbt in expanded:
            if not (0 <= x < OUT_W and 0 <= y < H and 0 <= z < OUT_D):
                raise RuntimeError(f'Serialized city block out of bounds: {(x, y, z)}')
            if (x, y, z) in placed:
                raise RuntimeError(f'Serialized city block collision at {(x, y, z)}')
            placed[(x, y, z)] = names[state]
            placed_state_ids[(x, y, z)] = state

        def span(value):
            start = value * OUTPUT_SCALE_NUM // OUTPUT_SCALE_DEN
            end = (value + 1) * OUTPUT_SCALE_NUM // OUTPUT_SCALE_DEN
            return range(start, end)

        def solid(logical_x, y, logical_z, label, building_index):
            for ox in span(logical_x):
                for oz in span(logical_z):
                    block = placed.get((ox, y, oz), 'minecraft:air')
                    if block == 'minecraft:air':
                        raise RuntimeError(
                            f'Building {building_index}: serialized {label} gap '
                            f'at logical ({logical_x},{y},{logical_z}), output ({ox},{y},{oz})')

        def entrance_door(logical_x, y, logical_z, building_index):
            # A double-width door is placed on the OUTER face of the scaled
            # wall cell. The inner depth cell is intentionally the doorway
            # passage; requiring a wall there would block the door swing.
            xs = list(span(logical_x))
            outer_z = max(span(logical_z))
            for ox in xs:
                if placed.get((ox, y, outer_z)) != 'minecraft:dark_oak_door':
                    raise RuntimeError(
                        f'Building {building_index}: scaled entrance door missing '
                        f'at output ({ox},{y},{outer_z})')

        checked = 0
        for spec in self.buildings:
            x1, z1, x2, z2, base_y, floors, shape, _style, _category, index = spec
            door_x = (x1 + x2) // 2
            stairs_name = self.style_stairs(_style)
            for level in range(floors):
                inset = 1 if (level == 2 and shape in
                              ('corner_mansion', 'observatory', 'courtyard', 'guildhall')) else 0
                ax1, az1, ax2, az2 = x1 + inset, z1 + inset, x2 - inset, z2 - inset
                floor_y = base_y + level * 4
                shaft = self.stairwell_bounds(x1, z1)
                for x in range(ax1, ax2 + 1):
                    for z in range(az1, az2 + 1):
                        if level > 0 and self.in_stairwell(x, z, shaft):
                            # The top step of the previous flight occupies one landing cell.
                            landing_z = shaft[2] if (level - 1) % 2 == 0 else shaft[3]
                            landing_x = shaft[0] if (level - 1) % 2 == 0 else shaft[1]
                            landing_block = (x == landing_x and z == landing_z)
                            for ox in span(x):
                                for oz in span(z):
                                    block = placed.get((ox, floor_y, oz), 'minecraft:air')
                                    expected = stairs_name if landing_block else 'minecraft:air'
                                    if block != expected:
                                        raise RuntimeError(
                                            f'Building {index}: serialized stairwell aperture/landing invalid '
                                            f'at output ({ox},{floor_y},{oz}); expected {expected}, got {block}')
                        else:
                            solid(x, floor_y, z, 'floor', index)
                for y in range(floor_y + 1, floor_y + 4):
                    for x in range(ax1, ax2 + 1):
                        solid(x, y, az1, 'front/back wall', index)
                        if x == door_x and az2 == z2 and y in (base_y + 1, base_y + 2):
                            entrance_door(x, y, az2, index)
                        else:
                            solid(x, y, az2, 'front/back wall', index)
                    for z in range(az1 + 1, az2):
                        solid(ax1, y, z, 'side wall', index)
                        solid(ax2, y, z, 'side wall', index)
            sx1, sx2, sz1, sz2 = self.stairwell_bounds(x1, z1)
            stairs_name = self.style_stairs(_style)
            for level in range(floors - 1):
                floor_y = base_y + level * 4
                if level % 2 == 0:
                    z_path = list(range(sz2, sz1 - 1, -1)); expected_facing = 'north'; lane_x = sx1
                else:
                    z_path = list(range(sz1, sz2 + 1)); expected_facing = 'south'; lane_x = sx2
                for step, z in enumerate(z_path):
                    y = floor_y + 1 + step
                    for ox in span(lane_x):
                        for oz in span(z):
                            block = placed.get((ox, y, oz), 'minecraft:air')
                            state_id = placed_state_ids.get((ox, y, oz))
                            actual_facing = state_properties[state_id].get('facing') if state_id is not None else None
                            if block != stairs_name or actual_facing != expected_facing:
                                raise RuntimeError(
                                    f'Building {index}: serialized stair missing/wrong facing at '
                                    f'({ox},{y},{oz}); expected {stairs_name} facing={expected_facing}, '
                                    f'got {block} facing={actual_facing}')
            roof_y = base_y + floors * 4
            for x in range(x1, x2 + 1):
                for z in range(z1, z2 + 1):
                    solid(x, roof_y, z, 'roof deck', index)
            roof_kind={'rowhouse':0,'tenement':0,'chapel':0,'corner_mansion':1,
                       'courtyard':2,'foundry':3,'market_hall':3,
                       'observatory':4,'waterworks':4,'watchhouse':1,'guildhall':1}.get(shape,(index+self.variant)%5)
            if roof_kind==0:
                roof_name=_style['roof']
                if index%2:
                    for z in range(z1,z2+1):
                        rise=min(z-z1,z2-z)
                        top_y=roof_y+1+rise
                        for x in range(x1+1,x2):
                            for ox in span(x):
                                for oz in span(z):
                                    if placed.get((ox,top_y,oz))!=roof_name:
                                        raise RuntimeError(f'Building {index}: serialized gable roof skin gap at {(ox,top_y,oz)}')
                    for end_x in (x1,x2):
                        for z in range(z1,z2+1):
                            rise=min(z-z1,z2-z); top_y=roof_y+1+rise
                            for yy in range(roof_y+1,top_y+1):
                                for ox in span(end_x):
                                    for oz in span(z):
                                        if placed.get((ox,yy,oz),'minecraft:air')=='minecraft:air':
                                            raise RuntimeError(f'Building {index}: serialized open gable at {(ox,yy,oz)}')
                else:
                    for x in range(x1,x2+1):
                        rise=min(x-x1,x2-x); top_y=roof_y+1+rise
                        for z in range(z1+1,z2):
                            for ox in span(x):
                                for oz in span(z):
                                    if placed.get((ox,top_y,oz))!=roof_name:
                                        raise RuntimeError(f'Building {index}: serialized gable roof skin gap at {(ox,top_y,oz)}')
                    for end_z in (z1,z2):
                        for x in range(x1,x2+1):
                            rise=min(x-x1,x2-x); top_y=roof_y+1+rise
                            for yy in range(roof_y+1,top_y+1):
                                for ox in span(x):
                                    for oz in span(end_z):
                                        if placed.get((ox,yy,oz),'minecraft:air')=='minecraft:air':
                                            raise RuntimeError(f'Building {index}: serialized open gable at {(ox,yy,oz)}')
            checked += 1

        if checked != BUILDINGS_PER_DISTRICT * 4:
            raise RuntimeError(f'Expected 28 serialized buildings, validated {checked}')
        print(f'Serialized NBT enclosure validation: {checked}/{len(self.buildings)} buildings, '
              f'0 floor/wall/roof-deck gaps after 3:2 expansion')

    def write(self,path):
        # Expand the logical plan to a 192x192 footprint. The integer interval
        # mapping is gap-free and non-overlapping: every logical tile becomes a
        # contiguous 1- or 2-block span on X and Z. Block-entity blocks (chests
        # and the jigsaw anchor) are emitted only once to avoid duplicate NBT.
        ordered = sorted(self.blocks.items(), key=lambda entry:(entry[0][1],entry[0][2],entry[0][0]))
        written_count = 0
        # Expand the logical plan before serializing the palette so special
        # block-state variants can be added safely. Doors are rebuilt as a
        # proper pair when the 3:2 transform gives their opening two blocks of
        # width; the second leaf gets the opposite hinge. The door remains on
        # the outer face of the scaled wall rather than becoming a 2x2 slab.
        expanded = []
        for (x,y,z),(state,nbt) in ordered:
            x0 = x * OUTPUT_SCALE_NUM // OUTPUT_SCALE_DEN
            x1 = (x + 1) * OUTPUT_SCALE_NUM // OUTPUT_SCALE_DEN - 1
            z0 = z * OUTPUT_SCALE_NUM // OUTPUT_SCALE_DEN
            z1 = (z + 1) * OUTPUT_SCALE_NUM // OUTPUT_SCALE_DEN - 1
            if nbt is not None:
                # Block entities (loot chests and the city jigsaw anchor) must
                # stay unique; their support/floor blocks are expanded below.
                expanded.append((x0,y,z0,state,nbt))
                continue

            palette_entry = self.palette[state]
            block_name = next(value for key,tag,value in palette_entry if key == 'Name')
            if block_name == 'minecraft:dark_oak_door':
                properties = {}
                for key,tag,value in palette_entry:
                    if key == 'Properties':
                        properties = {prop_key:prop_value for prop_key,prop_tag,prop_value in value}
                facing = properties.get('facing','south')
                if facing in ('north','south'):
                    along = list(range(x0,x1+1))
                    door_xs = along
                    door_z = z1 if facing == 'south' else z0
                else:
                    along = list(range(z0,z1+1))
                    door_face_x = x1 if facing == 'east' else x0
                    door_z = None
                for door_index, coordinate in enumerate(along):
                    if facing in ('north','south'):
                        ox,oz=coordinate,door_z
                    else:
                        ox,oz=door_face_x,coordinate
                    door_state=state
                    if door_index>0 and len(along)>1 and 'hinge' in properties:
                        flipped=dict(properties)
                        flipped['hinge']='right' if properties['hinge']=='left' else 'left'
                        door_state=self.state(block_name,flipped)
                    expanded.append((ox,y,oz,door_state,None))
                continue

            for oz in range(z0,z1+1):
                for ox in range(x0,x1+1):
                    expanded.append((ox,y,oz,state,None))

        self.validate_expanded_buildings(expanded)
        written_count = len(expanded)
        with open(path,'wb') as stream:
            with gzip.GzipFile(fileobj=stream,mode='wb',mtime=0,compresslevel=5) as gz:
                gz.write(bytes([COMPOUND]) + s_utf(''))
                gz.write(bytes([INT]) + s_utf('DataVersion') + struct.pack('>i',3465))
                gz.write(bytes([LIST]) + s_utf('size') + struct.pack('>bi',INT,3) + struct.pack('>iii',OUT_W,H,OUT_D))
                gz.write(bytes([LIST]) + s_utf('palette') + struct.pack('>bi',COMPOUND,len(self.palette)))
                for palette_entry in self.palette:
                    gz.write(payload(COMPOUND,palette_entry))
                gz.write(bytes([LIST]) + s_utf('blocks') + struct.pack('>bi',COMPOUND,written_count))
                batch=bytearray()
                for entry_index,(x,y,z,state,nbt) in enumerate(expanded,1):
                    batch.extend(bytes([LIST]) + s_utf('pos') + struct.pack('>bi',INT,3) + struct.pack('>iii',x,y,z))
                    batch.extend(bytes([INT]) + s_utf('state') + struct.pack('>i',state))
                    if nbt is not None:
                        batch.extend(bytes([COMPOUND]) + s_utf('nbt') + payload(COMPOUND,nbt))
                    batch.append(END)
                    if entry_index%8192==0:
                        gz.write(batch); batch.clear()
                if batch:
                    gz.write(batch)
                gz.write(bytes([LIST]) + s_utf('entities') + struct.pack('>bi',COMPOUND,0))
                gz.write(bytes([END]))
        return written_count,len(self.palette),path


if __name__ == '__main__':
    results=[]
    for variant,theme in enumerate(THEMES,1):
        city=City(1201+variant*9301,theme,variant)
        result=city.build()
        results.append(result)
        print(f'Generated variant {variant}: {result[0]} blocks, {result[1]} states, {result[2]}',flush=True)

    print('VEILBOUND v12.11 coherent districts, closed gables, rebuilt industrial roofs, terrain-seated rubble:')
    for result in results:
        print(result)
    print(f'Expected structure size: {OUT_W}x{H}x{OUT_D}; anchor output (96,{ANCHOR_Y},96); 28 closed district buildings + 12 POIs + 1 forum vault = 41 chests')