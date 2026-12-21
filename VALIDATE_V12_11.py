import gzip, json, re, struct
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parent
resources_root = root / 'src/main/resources'
data = resources_root / 'data'
errors = []
stats = {}

# Validate JSON resources and registry references.
json_files = list(resources_root.rglob('*.json'))
for path in json_files:
    try:
        json.loads(path.read_text(encoding='utf-8'))
    except Exception as exc:
        errors.append(f'Invalid JSON {path.relative_to(root)}: {exc}')
stats['json_files'] = len(json_files)

items_src = (root/'src/main/java/com/veilbound/registry/ModItems.java').read_text(encoding='utf-8')
mod_items = set(re.findall(r'ITEMS\.register\("([a-z0-9_]+)"', items_src))
blocks_src = (root/'src/main/java/com/veilbound/registry/ModBlocks.java').read_text(encoding='utf-8')
mod_blocks = set(re.findall(r'BLOCKS\.register\("([a-z0-9_]+)"', blocks_src))
all_loot = list((data/'veilbound/loot_tables').rglob('*.json'))
for path in all_loot:
    obj = json.loads(path.read_text(encoding='utf-8'))
    refs = []
    def walk(v):
        if isinstance(v, dict):
            if v.get('type') == 'minecraft:item' and isinstance(v.get('name'), str):
                refs.append(v['name'])
            for x in v.values(): walk(x)
        elif isinstance(v, list):
            for x in v: walk(x)
    walk(obj)
    missing = [x for x in refs if x.startswith('veilbound:') and x.split(':',1)[1] not in (mod_items | mod_blocks)]
    if missing:
        errors.append(f'Unregistered mod item(s) in {path.name}: {missing}')
    forbidden = [x for x in refs if x in {'veilbound:ward_prism','veilbound:resonance_loop','veilbound:survey_lens'}]
    if forbidden:
        errors.append(f'Class-bound kit item still present in loot table {path.name}: {forbidden}')
stats['loot_tables'] = len(all_loot)

story_builder = (root/'src/main/java/com/veilbound/world/RiftStructureBuilder.java').read_text(encoding='utf-8')
for item in ['WARD_PRISM','RESONANCE_LOOP','SURVEY_LENS']:
    if f'ModItems.{item}.get()' in story_builder:
        errors.append(f'Class-bound equipment still granted in story cache: {item}')

# Validate model/blockstate references across the complete resource tree.
model_root = resources_root / 'assets/veilbound/models'
for path in model_root.rglob('*.json'):
    try:
        obj = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        continue
    def check_asset_refs(value, current_path=path):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in ('parent', 'model') and isinstance(child, str) and child.startswith('veilbound:'):
                    namespace, model_name = child.split(':', 1)
                    candidate = resources_root / 'assets' / namespace / 'models' / (model_name + '.json')
                    if not candidate.exists():
                        errors.append(f'{current_path.relative_to(root)} references missing model {child}')
                elif key == 'texture' and isinstance(child, str) and not child.startswith('#'):
                    namespace, texture_name = child.split(':', 1) if ':' in child else ('minecraft', child)
                    candidate = resources_root / 'assets' / namespace / 'textures' / (texture_name + '.png')
                    if not candidate.exists():
                        errors.append(f'{current_path.relative_to(root)} references missing texture {child}')
                check_asset_refs(child, current_path)
        elif isinstance(value, list):
            for child in value:
                check_asset_refs(child, current_path)
    check_asset_refs(obj)

# Renderer texture paths must resolve to real PNGs, not merely have a file with
# the expected dimensions somewhere in the entity texture directory.
for renderer_name in ['RiftBruteRenderer.java','RiftStalkerRenderer.java','RiftEchoRenderer.java','RiftWardenRenderer.java']:
    renderer_path = root/'src/main/java/com/veilbound/client'/renderer_name
    renderer_text = renderer_path.read_text(encoding='utf-8')
    paths = re.findall(r'textures/entity/[a-z0-9_]+\.png', renderer_text)
    if not paths:
        errors.append(f'{renderer_name} does not declare an entity texture path')
    for texture_path in paths:
        if not (resources_root/'assets/veilbound'/texture_path).exists():
            errors.append(f'{renderer_name} references missing texture {texture_path}')

# Village structure set and custom structure references.
city_structure = json.loads((data/'veilbound/worldgen/structure/ruined_city.json').read_text(encoding='utf-8'))
city_range = city_structure.get('max_distance_from_center')
if city_structure.get('terrain_adaptation') == 'beard_thin':
    if not isinstance(city_range, int) or not (1 <= city_range <= 116):
        errors.append(f'Jigsaw max_distance_from_center must be 1..116 with beard_thin, found {city_range}')
elif not isinstance(city_range, int) or not (1 <= city_range <= 128):
    errors.append(f'Jigsaw max_distance_from_center must be 1..128, found {city_range}')
if city_structure.get('size') != 1:
    errors.append('City is a single-template jigsaw and must keep size=1')

village_path = data/'minecraft/worldgen/structure_set/villages.json'
village_set = json.loads(village_path.read_text(encoding='utf-8'))
placement = village_set['placement']
if (placement.get('spacing'), placement.get('separation'), placement.get('salt')) != (34,8,10387312):
    errors.append('Village placement grid differs from expected vanilla values')
if village_set.get('structures') != [{'structure':'veilbound:ruined_city','weight':1}]:
    errors.append('Vanilla village structure set is not replaced only by ruined_city')
pool = json.loads((data/'veilbound/worldgen/template_pool/ruined_city/start.json').read_text(encoding='utf-8'))
nbt_dir = data/'veilbound/structures/ruined_city'
loot_table_names = {p.stem for p in (data/'veilbound/loot_tables/chests/city').glob('*.json')}
if loot_table_names != {'archives','workshop','market','residential','observatory','vault'}:
    errors.append(f'Unexpected city loot table set: {sorted(loot_table_names)}')

# Compact in-memory NBT parser: decompresses each template once and reads only
# the fields needed for structural, chest-support and palette validation.
END,BYTE,SHORT,INT,LONG,FLOAT,DOUBLE,BYTE_ARRAY,STRING,LIST,COMPOUND,INT_ARRAY,LONG_ARRAY = range(13)

def read_utf(buf, off):
    n = struct.unpack_from('>H', buf, off)[0]
    off += 2
    return bytes(buf[off:off+n]).decode('utf-8'), off+n

def skip_payload(buf, off, tag):
    if tag == BYTE: return off+1
    if tag == SHORT: return off+2
    if tag == INT or tag == FLOAT: return off+4
    if tag == LONG or tag == DOUBLE: return off+8
    if tag == STRING:
        n = struct.unpack_from('>H',buf,off)[0]
        return off+2+n
    if tag in (BYTE_ARRAY,INT_ARRAY,LONG_ARRAY):
        n = struct.unpack_from('>i',buf,off)[0]
        return off+4+n*({BYTE_ARRAY:1,INT_ARRAY:4,LONG_ARRAY:8}[tag])
    if tag == LIST:
        element = buf[off]
        count = struct.unpack_from('>i',buf,off+1)[0]
        off += 5
        for _ in range(count): off = skip_payload(buf,off,element)
        return off
    if tag == COMPOUND:
        while True:
            child = buf[off]; off += 1
            if child == END: return off
            _,off = read_utf(buf,off)
            off = skip_payload(buf,off,child)
    raise ValueError(f'Unsupported NBT tag {tag}')

def read_palette(buf, off):
    element = buf[off]
    count = struct.unpack_from('>i',buf,off+1)[0]
    off += 5
    if element != COMPOUND: raise ValueError('Palette is not a compound list')
    names=[]
    properties=[]
    for _ in range(count):
        name=None
        props={}
        while True:
            child=buf[off]; off+=1
            if child==END: break
            key,off=read_utf(buf,off)
            if key=='Name' and child==STRING:
                name,off=read_utf(buf,off)
            elif key=='Properties' and child==COMPOUND:
                props,off=read_small_compound(buf,off,{'facing','half','hinge','open','powered','waterlogged'})
            else:
                off=skip_payload(buf,off,child)
        if name is None: raise ValueError('Palette entry has no Name')
        names.append(name)
        properties.append(props)
    return names,properties,off

def read_small_compound(buf, off, wanted):
    result={}
    while True:
        child=buf[off]; off+=1
        if child==END: return result,off
        key,off=read_utf(buf,off)
        if key in wanted and child==STRING:
            result[key],off=read_utf(buf,off)
        else:
            off=skip_payload(buf,off,child)

def read_block(buf, off):
    pos=None; state=None; nbt={}
    while True:
        child=buf[off]; off+=1
        if child==END: break
        key,off=read_utf(buf,off)
        if key=='pos' and child==LIST:
            element=buf[off]
            count=struct.unpack_from('>i',buf,off+1)[0]
            off+=5
            if element!=INT or count!=3: raise ValueError('Invalid block pos list')
            pos=struct.unpack_from('>iii',buf,off); off+=12
        elif key=='state' and child==INT:
            state=struct.unpack_from('>i',buf,off)[0]; off+=4
        elif key=='nbt' and child==COMPOUND:
            nested,off=read_small_compound(buf,off,{'LootTable','name'})
            nbt.update(nested)
        else:
            off=skip_payload(buf,off,child)
    if pos is None or state is None: raise ValueError('Block is missing pos or state')
    return pos,state,nbt,off

nbt_files = sorted(nbt_dir.glob('*.nbt'))
stats['city_variants'] = len(nbt_files)
if len(pool.get('elements',[])) != 5:
    errors.append('City template pool should point to five variants')
if len(nbt_files) != 5:
    errors.append(f'Expected five city NBT files, found {len(nbt_files)}')
for element in pool.get('elements',[]):
    location = element.get('element',{}).get('location','')
    name = location.rsplit('/',1)[-1] + '.nbt'
    if not (nbt_dir/name).exists():
        errors.append(f'Missing structure template {location}')

stats['chests_per_city'] = 41
for path in nbt_files:
    try:
        raw=gzip.decompress(path.read_bytes())
        buf=memoryview(raw)
        if buf[0] != COMPOUND: raise ValueError('NBT root is not a compound')
        _,off=read_utf(buf,1)
        size=None; palette=None; palette_properties=None; block_count=0; chest=[]; jigs=[]; doors=[]; block_ids=set(); max_y=0
        stair_count=0; stair_facings={}; support_counts={'iron_bars':0,'fence':0,'chains':0,'rods':0,'lanterns':0}
        current_y=None; previous_layer=set(); current_layer=set(); last_y=-1; block_map={}
        while True:
            tag=buf[off]; off+=1
            if tag==END: break
            key,off=read_utf(buf,off)
            if key=='size' and tag==LIST:
                element=buf[off]
                count=struct.unpack_from('>i',buf,off+1)[0]
                off+=5
                if element!=INT or count!=3: raise ValueError('Invalid size list')
                size=list(struct.unpack_from('>iii',buf,off)); off+=12
            elif key=='palette' and tag==LIST:
                palette,palette_properties,off=read_palette(buf,off)
            elif key=='blocks' and tag==LIST:
                element=buf[off]
                block_count=struct.unpack_from('>i',buf,off+1)[0]
                off+=5
                if element!=COMPOUND: raise ValueError('Blocks are not a compound list')
                for _ in range(block_count):
                    (x,y,z),state_index,block_nbt,off=read_block(buf,off)
                    if y<last_y: raise ValueError('NBT block entries are not sorted by Y')
                    if y!=current_y:
                        previous_layer=current_layer if current_y is not None and y==current_y+1 else set()
                        current_layer=set(); current_y=y; last_y=y
                    if palette is None or state_index<0 or state_index>=len(palette):
                        raise ValueError(f'Invalid palette index {state_index}')
                    block_name=palette[state_index]
                    block_map[(x,y,z)]=block_name
                    if not (0<=x<192 and 0<=y<72 and 0<=z<192):
                        errors.append(f'{path.name} has out-of-bounds block {(x,y,z)}')
                        continue
                    max_y=max(max_y,y); block_ids.add(block_name)
                    if block_name!='minecraft:air': current_layer.add((x,z))
                    if block_name=='minecraft:chest':
                        chest.append((block_nbt.get('LootTable'),(x,y,z),(x,z) in previous_layer))
                    if block_name=='minecraft:dark_oak_door':
                        doors.append((x,y,z,palette_properties[state_index]))
                    if block_name.endswith('_stairs'):
                        stair_count += 1
                        facing = palette_properties[state_index].get('facing', 'missing')
                        stair_facings[facing] = stair_facings.get(facing, 0) + 1
                    if block_name == 'minecraft:iron_bars': support_counts['iron_bars'] += 1
                    if block_name == 'minecraft:dark_oak_fence': support_counts['fence'] += 1
                    if block_name == 'minecraft:chain': support_counts['chains'] += 1
                    if block_name == 'minecraft:lightning_rod': support_counts['rods'] += 1
                    if block_name in ('minecraft:lantern','minecraft:soul_lantern'): support_counts['lanterns'] += 1
                    if block_name=='minecraft:jigsaw':
                        jigs.append((block_nbt.get('name'),(x,y,z)))
            else:
                off=skip_payload(buf,off,tag)

        if size != [192,72,192]: errors.append(f'{path.name} has unexpected size {size}')
        if not (650000 <= block_count <= 192*72*192):
            errors.append(f'{path.name} has implausible sparse block count {block_count}')
        if len(chest)!=41: errors.append(f'{path.name} has {len(chest)} chests, expected 41')
        # Every door must contain matching upper/lower halves. When a scaled
        # opening is two blocks wide, its two leaves must use opposite hinges.
        door_parts={}
        for dx,dy,dz,props in doors:
            half=props.get('half')
            hinge=props.get('hinge')
            door_parts.setdefault((dx,dz),{})[half]=hinge
        for location,parts in door_parts.items():
            if set(parts)!={'lower','upper'} or parts.get('lower')!=parts.get('upper'):
                errors.append(f'{path.name} has an incomplete door pair at {location}: {parts}')
        lower_hinges={pos:parts.get('lower') for pos,parts in door_parts.items()}
        for (dx,dz),hinge in lower_hinges.items():
            for nx, nz in ((dx+1, dz), (dx, dz+1)):
                neighbor=lower_hinges.get((nx,nz))
                if neighbor is not None and neighbor==hinge:
                    errors.append(f'{path.name} has adjacent double-door leaves with matching hinges at {(dx,dz)} / {(nx,nz)}')
        if not doors: errors.append(f'{path.name} contains no usable entrance doors')
        if stair_count < 750: errors.append(f'{path.name} has too few stair blocks ({stair_count}); indoor/exterior stairways may be absent')
        if not all(stair_facings.get(direction,0) for direction in ('north','south')):
            errors.append(f'{path.name} is missing one direction of the alternating internal stair runs: {stair_facings}')
        if support_counts['iron_bars'] < 10 or support_counts['fence'] < 10:
            errors.append(f'{path.name} has too few supported railings: {support_counts}')
        if support_counts['rods'] < 4 or support_counts['lanterns'] < 10:
            errors.append(f'{path.name} has too few supported architectural lights/rods: {support_counts}')
        if len(jigs)!=1 or jigs[0]!=('veilbound:city_anchor',(96,10,96)):
            errors.append(f'{path.name} jigsaw anchor invalid: {jigs}')
        if len(block_ids)<30: errors.append(f'{path.name} has too little block variety: {len(block_ids)} ids')
        if max_y<42: errors.append(f'{path.name} has no tall multi-storey structures (max y={max_y})')
        # Reconstruct the deterministic plot plan and verify the continuous
        # roof skin AND both closed triangular end faces in the actual NBT.
        try:
            import generate_city_templates as citygen
            variant=int(path.stem.rsplit('_',1)[1])
            plan=citygen.City(1201+variant*9301,citygen.THEMES[variant-1],variant)
            plan.make_height_map(); plan.building_plots()
            def out_span(value):
                return range(value*3//2,(value+1)*3//2)
            checked_gables=0
            for spec in plan.buildings:
                x1,z1,x2,z2,base_y,floors,shape,style,_category,index=spec
                roof_kind={'rowhouse':0,'tenement':0,'chapel':0,'corner_mansion':1,
                           'courtyard':2,'foundry':3,'market_hall':3,
                           'observatory':4,'waterworks':4,'watchhouse':1,'guildhall':1}.get(shape,(index+variant)%5)
                if roof_kind!=0: continue
                roof_y=base_y+floors*4
                roof_name=style['roof']
                if index%2:
                    # Ridge runs along X; each Z strip must contain a complete roof row.
                    for logical_z in range(z1,z2+1):
                        rise=min(logical_z-z1,z2-logical_z)
                        top_y=roof_y+1+rise
                        for logical_x in range(x1+1,x2):
                            for ox in out_span(logical_x):
                                for oz in out_span(logical_z):
                                    actual=block_map.get((ox,top_y,oz),'minecraft:air')
                                    if actual!=roof_name:
                                        errors.append(f'{path.name} has gable roof skin gap at {(ox,top_y,oz)}: {actual}')
                                        raise StopIteration
                    for end_x in (x1,x2):
                        for logical_z in range(z1,z2+1):
                            rise=min(logical_z-z1,z2-logical_z)
                            top_y=roof_y+1+rise
                            for yy in range(roof_y+1,top_y+1):
                                for ox in out_span(end_x):
                                    for oz in out_span(logical_z):
                                        if block_map.get((ox,yy,oz),'minecraft:air')=='minecraft:air':
                                            errors.append(f'{path.name} has serialized open gable at {(ox,yy,oz)}')
                                            raise StopIteration
                else:
                    # Ridge runs along Z; each X strip must contain a complete roof row.
                    for logical_x in range(x1,x2+1):
                        rise=min(logical_x-x1,x2-logical_x)
                        top_y=roof_y+1+rise
                        for logical_z in range(z1+1,z2):
                            for ox in out_span(logical_x):
                                for oz in out_span(logical_z):
                                    actual=block_map.get((ox,top_y,oz),'minecraft:air')
                                    if actual!=roof_name:
                                        errors.append(f'{path.name} has gable roof skin gap at {(ox,top_y,oz)}: {actual}')
                                        raise StopIteration
                    for end_z in (z1,z2):
                        for logical_x in range(x1,x2+1):
                            rise=min(logical_x-x1,x2-logical_x)
                            top_y=roof_y+1+rise
                            for yy in range(roof_y+1,top_y+1):
                                for ox in out_span(logical_x):
                                    for oz in out_span(end_z):
                                        if block_map.get((ox,yy,oz),'minecraft:air')=='minecraft:air':
                                            errors.append(f'{path.name} has serialized open gable at {(ox,yy,oz)}')
                                            raise StopIteration
                checked_gables+=1
            if checked_gables==0:
                errors.append(f'{path.name} unexpectedly contains no gable-roof buildings')
        except StopIteration:
            pass
        except Exception as exc:
            errors.append(f'{path.name} gable reconstruction failed: {exc}')
        for loot,pos,supported in chest:
            if not loot or not loot.startswith('veilbound:chests/city/'):
                errors.append(f'{path.name} invalid loot reference {loot}')
            elif loot.rsplit('/',1)[-1] not in loot_table_names:
                errors.append(f'{path.name} missing loot table {loot}')
            if not supported: errors.append(f'{path.name} chest has no supporting block at {pos}')
        stats[path.name]={'blocks':block_count,'palette':len(palette or []),'unique_blocks':len(block_ids),'doors':len(door_parts),'stairs':stair_count,'stair_facings':stair_facings,'support_fittings':support_counts,'top_y':max_y}
    except Exception as exc:
        errors.append(f'NBT parse failed {path.name}: {exc}')

# Texture dimensions, alpha channel and renderer reference.
asset_root = root/'src/main/resources/assets/veilbound/textures'
guide_path = asset_root/'entity/goblin_guide.png'
guide_bytes = guide_path.read_bytes()
if not guide_bytes.startswith(b'\x89PNG\r\n\x1a\n'):
    errors.append('goblin_guide.png has an invalid PNG signature')
elif len(guide_bytes) < 24:
    errors.append('goblin_guide.png is truncated')
else:
    guide_size = struct.unpack_from('>II', guide_bytes, 16)
    if guide_size != (64,64): errors.append(f'goblin_guide.png has unexpected size {guide_size}')
renderer = (root/'src/main/java/com/veilbound/client/GoblinGuideRenderer.java').read_text(encoding='utf-8')
if 'ModelLayers.VILLAGER' not in renderer or 'textures/entity/goblin_guide.png' not in renderer:
    errors.append('Goblin guide renderer does not use expected VillagerModel texture')

# Boss/entity balance config and build launcher sanity checks.
veilbound = (root/'src/main/java/com/veilbound/Veilbound.java').read_text(encoding='utf-8')
if veilbound.count('ModConfig.Type.SERVER') != 2:
    errors.append('Boss/entity balance configs are not both SERVER configs')
entity_cfg = (root/'src/main/java/com/veilbound/config/EntityBalanceConfig.java').read_text(encoding='utf-8')
if 'renderScale' not in entity_cfg or 'render_scale' not in entity_cfg:
    errors.append('Regular entity render scale not configurable')
launcher = (root/'BUILD_VEILBOUND_V12_11.bat').read_text(encoding='utf-8')
ps = (root/'VEILBOUND_BUILD_V12_11.ps1').read_text(encoding='utf-8-sig')
for needle in ['VEILBOUND_BUILD_V12_11.ps1','v12.11']:
    if needle.lower() not in launcher.lower(): errors.append(f'V12 launcher missing {needle}')
for needle in ['workspaces\\v12_11','build_v12_11_','AUTO BUILD v12.11']:
    if needle.lower() not in ps.lower(): errors.append(f'V12 build script missing {needle}')

# Docs should reflect the new template and no longer describe the old 128x52x128 city.
for filename in ['README_V12_11_RU.md','PATCH_V12_11_INSTALL_RU.txt','V12_11_CITY_TEST_CHECKLIST_RU.md']:
    path=root/filename
    if not path.exists():
        errors.append(f'Missing documentation file {filename}')
        continue
    text=path.read_text(encoding='utf-8')
    if '192×72×192' not in text and '192 x 72 x 192' not in text:
        errors.append(f'{filename} missing updated city dimensions')
    if '128×52×128' in text or '128 x 52 x 128' in text:
        errors.append(f'{filename} contains stale structure dimensions')

# Monster texture atlas, renderer and attack-state validation.
from PIL import Image
entity_tex = root/'src/main/resources/assets/veilbound/textures/entity'
monster_files = ['rift_brute.png','rift_stalker.png','rift_echo.png','rift_warden.png'] + [f'rift_warden_act{i}.png' for i in range(1,6)]
monster_hashes=set()
for filename in monster_files:
    path=entity_tex/filename
    if not path.exists():
        errors.append(f'Missing monster texture {filename}')
        continue
    try:
        image=Image.open(path).convert('RGBA')
        if image.size != (256,256): errors.append(f'{filename} must be 256x256, found {image.size}')
        color_counts=image.getcolors(maxcolors=256*256) or []
        colors=len(color_counts)
        if colors < 40: errors.append(f'{filename} has too little texture color variation ({colors})')
        alpha_counts=image.getchannel('A').getcolors(maxcolors=256*256) or []
        alpha_pixels=sum(count for count, alpha in alpha_counts if alpha > 0)
        if alpha_pixels == 0: errors.append(f'{filename} is fully transparent')
        if alpha_pixels < 2500: errors.append(f'{filename} mapped UV surface coverage is unexpectedly sparse ({alpha_pixels} opaque pixels)')
        monster_hashes.add(__import__('hashlib').sha256(path.read_bytes()).hexdigest())
    except Exception as exc:
        errors.append(f'{filename}: PNG read failure: {exc}')
if len(monster_hashes) != len(monster_files)-1: errors.append('Monster texture files are missing or unexpected duplicates (rift_warden.png intentionally aliases act1)')

java_root=root/'src/main/java/com/veilbound'
models={
 'RiftBruteModel.java':['getRiftAttackPhase','body.xRot','rightLeg.xRot','lowerJaw.xRot','chestCore.xRot','rootPart.z','rootPart.xRot','modelRoot'],
 'RiftStalkerModel.java':['getRiftAttackPhase','body.yRot','rightLeg.xRot','rearTip.xRot','leftFeelers.zRot','rootPart.z','rootPart.xRot','modelRoot'],
 'RiftSoldierModel.java':['getRiftAttackPhase','body.xRot','rightLeg.xRot','chestNode.xRot','leftTendril.zRot','rootPart.z','rootPart.xRot','modelRoot'],
 'RiftWardenModel.java':['getRiftAttackPhase','body.yRot','rightLeg.xRot','coreFrame.xRot','leftMantle.zRot','rootPart.z','rootPart.xRot','modelRoot']}
for filename,needles in models.items():
    path=java_root/'client'/filename
    text=path.read_text(encoding='utf-8')
    if 'LayerDefinition.create(mesh, 256, 256)' not in text: errors.append(f'{filename} does not declare 256x256 atlas')
    for needle in needles:
        if needle not in text: errors.append(f'{filename} missing full-body animation channel {needle}')
    phase_token = 'meleePhase' if filename == 'RiftWardenModel.java' else 'phase'
    for phase in [f'{phase_token} == 1',f'{phase_token} == 2',f'{phase_token} == 3']:
        if phase not in text: errors.append(f'{filename} missing attack animation phase {phase}')

# Check that extra UV islands in Java match the manifest generated beside the atlases.
manifest_path=root/'MONSTER_UV_LAYOUT_V12_9.json'
if not manifest_path.exists():
    errors.append('Missing MONSTER_UV_LAYOUT_V12_9.json (the validated v12.9 monster UV baseline)')
else:
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    uv_sources={'brute':'RiftBruteModel.java','stalker':'RiftStalkerModel.java','echo':'RiftSoldierModel.java','warden':'RiftWardenModel.java'}
    for kind,filename in uv_sources.items():
        text=(java_root/'client'/filename).read_text(encoding='utf-8')
        atlas_rects=[]
        for part,entry in manifest['layout'][kind].items():
            uv=entry['uv']; dx,dy,dz=entry['size']; u,v=uv
            # Every model UV offset must appear in source. Ternary left/right
            # expressions are accepted if the coordinate numbers occur in that file.
            if f'texOffs({u}, {v})' not in text and f'texOffs({u},{v})' not in text:
                if str(u) not in text or str(v) not in text:
                    errors.append(f'{kind} UV missing in {filename}: {part} {uv}')
            dx,dy,dz=float(dx),float(dy),float(dz)
            # Exact vanilla ModelPart.Cube atlas net. Top and bottom are dx x dz;
            # the four side rectangles form a separate strip below them.
            faces={
                'left':(u,v+dz,u+dz,v+dz+dy),
                'front':(u+dz,v+dz,u+dz+dx,v+dz+dy),
                'right':(u+dz+dx,v+dz,u+2*dz+dx,v+dz+dy),
                'back':(u+2*dz+dx,v+dz,u+2*dz+2*dx,v+dz+dy),
                'top':(u+dz,v,u+dz+dx,v+dz),
                'bottom':(u+dz+dx,v,u+dz+2*dx,v+dz)}
            for face,rect in faces.items():
                x0,y0,x1,y1=rect
                if x0 < 0 or y0 < 0 or x1 > 256 or y1 > 256:
                    errors.append(f'{kind} UV out of 256x256 atlas: {part}.{face} {rect}')
                atlas_rects.append((part,face,rect))
        # UV islands must not share pixels between different faces/cubes.
        for i,(part_a,face_a,a) in enumerate(atlas_rects):
            for part_b,face_b,b in atlas_rects[i+1:]:
                if min(a[2],b[2])-max(a[0],b[0]) > 0.01 and min(a[3],b[3])-max(a[1],b[1]) > 0.01:
                    errors.append(f'{kind} UV overlap: {part_a}.{face_a} vs {part_b}.{face_b}')
    echo_model=(java_root/'client/RiftSoldierModel.java').read_text(encoding='utf-8')
    if 'texOffs(114, 17)' not in echo_model or 'texOffs(16, 32)' in echo_model:
        errors.append('Echo right tendril UV is still mapped to the vanilla skin area')

# v12.11 retains the separately validated v12.9 monster texture pass unchanged.
texture_generator=(root/'generate_monster_textures_v129.py').read_text(encoding='utf-8')
if 'for offset in range(0,w,5)' in texture_generator:
    errors.append('Texture generator still contains the old periodic horizontal stripe pass')
if texture_generator.find('for yy in range(y0,y1):') > texture_generator.find('Large, irregular mineral/organic islands'):
    errors.append('Texture islands are painted before the base pass and would be overwritten')
if "'version':'12.9'" not in texture_generator:
    errors.append('Retained monster texture generator manifest is not the validated v12.9 baseline')

# The complete city generator must validate both the logical shell and the
# serialized 3:2-expanded cells before writing each NBT template.
city_generator=(root/'generate_city_templates.py').read_text(encoding='utf-8')
if "style=self.theme['styles'][district % len(self.theme['styles'])]" not in city_generator:
    errors.append('District palettes are not kept coherent')
if 'Fully surfaced gable roof' not in city_generator or 'continuous gable roof skin' not in city_generator or 'open gable end' not in city_generator:
    errors.append('Pitched roofs are missing continuous roof-skin and closed gable-end generation/validation')
if 'The old sawtooth profile read as long floating brick ledges' not in city_generator:
    errors.append('Industrial roof rework comment/signature is missing')
if 'def chest(self, x, y, z, loot):' not in city_generator or 'Could not place supported loot chest' not in city_generator:
    errors.append('Loot chest placement does not fail safely when no supported cell is available')
if "self.protected_chests != set(chest_positions)" not in city_generator:
    errors.append('Generator does not compare the protected chest registry to actual chest blocks')
if 'def validate_building_enclosures(self):' not in city_generator:
    errors.append('City generator is missing logical building enclosure validation')
if 'def validate_expanded_buildings(self, expanded):' not in city_generator:
    errors.append('City generator is missing serialized 3:2 enclosure validation')
if 'self.validate_expanded_buildings(expanded)' not in city_generator:
    errors.append('City generator does not run serialized enclosure validation before NBT write')
if 'def draw_internal_stairwell(' not in city_generator or 'stairwell_bounds' not in city_generator:
    errors.append('City generator is missing connected indoor stairwell and floor openings')
if 'self.validate_architecture_supports()' not in city_generator or 'def validate_architecture_supports(' not in city_generator:
    errors.append('City generator does not run the exterior support audit')
if 'self.protected_supports' not in city_generator or 'self.protected_stairs' not in city_generator:
    errors.append('Structural piers/stairs are not protected from later decorative overwrites')
if "self.external_stair_specs.append((stair_x, step_y, step_z, stairs, 'north', ground_y))" not in city_generator:
    errors.append('External stair flights are not registered for facing/support validation')
if "self.add_support_column(pier_x, step_z, step_y, style['trim'], ground_y)" not in city_generator:
    errors.append('External stair treads do not tie into the separate support pier')
if 'entrance_door(x, y, az2, index)' not in city_generator:
    errors.append('Serialized enclosure checker does not explicitly allow the two-cell door passage')
if "self.put(wx,wy,z2-1,style['wall'])" not in city_generator:
    errors.append('Front window does not have an opaque interior backing')
if "self.put(x2-1,wy,wz,style['wall'])" not in city_generator:
    errors.append('Side window does not have an opaque interior backing')
if 'for wy in (fy+1,fy+2)' in city_generator:
    errors.append('Old 2x2 paired window slots remain in city generator')

# Make sure all four entities use the synchronized attack goal instead of vanilla raised-arm zombie attack.
animated=(java_root/'world/RiftAnimatedZombie.java').read_text(encoding='utf-8')
goal=(java_root/'world/RiftMeleeAttackGoal.java').read_text(encoding='utf-8')
if 'removeAllGoals(goal -> goal instanceof ZombieAttackGoal)' not in animated:
    errors.append('Vanilla ZombieAttackGoal was not replaced')
if 'new RiftMeleeAttackGoal' not in animated: errors.append('Custom melee attack goal is not registered')
for phrase in ['beginRiftAttackWindup','beginRiftAttackImpact','clearRiftAttackAnimation']:
    if phrase not in animated: errors.append(f'Attack phase sync missing {phrase}')
for phrase in ['checkAndPerformAttack(LivingEntity target, double distanceToTargetSqr)','isWithinAttackReach(target, distanceToTargetSqr)','super.checkAndPerformAttack(target, distanceToTargetSqr)','windupRemaining','impactDelayRemaining']:
    if phrase not in goal: errors.append(f'Attack goal missing impact scheduling element {phrase}')
if 'impactDelayRemaining = 3' not in goal:
    errors.append('Melee damage is not delayed into the visible impact phase')
if 'entityData.set(RIFT_ATTACK_TICKS, 8)' not in animated:
    errors.append('Impact phase does not compensate for same-tick timer decrement')
# Critical v12.11 bug: phase 1 used to keep the same synchronized tick value
# for the entire wind-up. Require an actual decrement in the shared tick path.
if 'entityData.set(RIFT_ATTACK_TICKS, ticks - 1);' not in animated:
    errors.append('Synchronized attack phase timer is not decremented on the server')
if 'Every synchronized phase advances on the server' not in animated:
    errors.append('Attack timer fix/comment is missing from RiftAnimatedZombie')
if 'entityData.set(RIFT_ATTACK_TICKS, 10)' not in animated:
    errors.append('Recovery phase duration is missing')

for entity_name in ['RiftBrute.java','RiftStalker.java','RiftEcho.java','RiftWarden.java']:
    text=(java_root/'world'/entity_name).read_text(encoding='utf-8')
    if 'extends RiftAnimatedZombie' not in text: errors.append(f'{entity_name} does not use staged melee animation base')

# The generic entry point must not silently launch the obsolete v11 build.
generic_launcher=(root/'BUILD_WINDOWS.bat').read_text(encoding='utf-8')
if 'BUILD_VEILBOUND_V12_11.bat' not in generic_launcher:
    errors.append('BUILD_WINDOWS.bat does not delegate to the current v12.11 launcher')
if 'BUILD_VEILBOUND_V11.bat' in generic_launcher:
    errors.append('BUILD_WINDOWS.bat still invokes the obsolete v11 launcher')

# Validate the v12.11 attack wind-up timeline has actual per-tick progress for
# every configured mob (5/8/11/12 ticks), followed by impact and recovery.
for entity_file, duration in [('RiftStalker.java',5),('RiftEcho.java',8),('RiftBrute.java',11),('RiftWarden.java',12)]:
    entity_text=(java_root/'world'/entity_file).read_text(encoding='utf-8')
    if f'riftAttackWindupTicks() {{ return {duration}; }}' not in entity_text:
        errors.append(f'{entity_file} attack wind-up duration mismatch')
# A phase-1 model must read the synchronized tick value, not hard-code its pose.
for filename in models:
    model_text=(java_root/'client'/filename).read_text(encoding='utf-8')
    if 'entity.getRiftAttackTicks()' not in model_text:
        errors.append(f'{filename} does not read the synchronized attack timer')

# Forge 1.20.1 HumanoidModel extends AgeableListModel and has no root() accessor.
# Every custom ZombieModel must keep the constructor ModelPart and reuse that root.
for filename in models:
    model_text=(java_root/'client'/filename).read_text(encoding='utf-8')
    if 'private final ModelPart modelRoot;' not in model_text or 'this.modelRoot = root;' not in model_text:
        errors.append(f'{filename} does not retain its constructor root ModelPart')
    if 'root()' in model_text:
        errors.append(f'{filename} still calls the unavailable HumanoidModel.root() method')

# Balanced delimiters for all changed Java sources (lexical sanity only, not a Forge compile).
changed_java=[java_root/'world/RiftAnimatedZombie.java',java_root/'world/RiftMeleeAttackGoal.java'] + [java_root/'world'/f for f in ['RiftBrute.java','RiftStalker.java','RiftEcho.java','RiftWarden.java']] + [java_root/'client'/n for n in list(models)]
for path in changed_java:
    text=path.read_text(encoding='utf-8')
    text=re.sub(r'/\*.*?\*/|//[^\n]*','',text,flags=re.S)
    text=re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'','""',text)
    balance=0
    for ch in text:
        if ch=='{': balance+=1
        elif ch=='}': balance-=1
        if balance<0: break
    if balance!=0: errors.append(f'{path.name}: Java brace balance {balance}')

print('VEILBOUND v12.11 FULL RESOURCE + ARCHITECTURE STATIC VALIDATION:')
for key,value in stats.items(): print(f'  {key}: {value}')
print(f'  errors: {len(errors)}')
for error in errors: print('ERROR:',error)
if errors: raise SystemExit(1)
print('STATIC_VALIDATION_OK')