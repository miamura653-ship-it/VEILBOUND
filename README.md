# VEILBOUND 1.3.2

**Current source release: v12.11 — City Architecture Rebuild**

Minecraft 1.20.1 · Forge 47.4.32 · JDK 17 · Gradle 8.10.2

## Current source files

- `generate_city_templates.py` — deterministic city generator; writes all five NBT templates.
- `VALIDATE_V12_11.py` — validates resources, city NBT, chests, stair directions and continuous gable roof skins.
- `BUILD_VEILBOUND_V12_11.bat` / `VEILBOUND_BUILD_V12_11.ps1` — isolated Windows build launcher.

## v12.11 city

- Five city variants, each 192×72×192 blocks.
- 28 buildings, 12 POIs and exactly 41 real loot chests per variant.
- Continuous stepped gable roof surfaces and closed triangular end walls, checked after NBT serialization and 3:2 scaling.
- Industrial roofs use sealed decks with recessed clerestory skylights.
- Mansard roofs use capped 3×3 access huts and continuous parapets.
- Supported canopies and bay windows; terrain-following rubble.
- Alternating stairwell flights with facing checks.

Monster models, textures and Java attack animation code are retained from the v12.9/v12.10 baseline.

## Rebuild and validate

From the repository root:

```powershell
python -m pip install pillow
python -m py_compile generate_city_templates.py VALIDATE_V12_11.py
python generate_city_templates.py
python VALIDATE_V12_11.py
```

Continue only when the validator prints `STATIC_VALIDATION_OK`, then run `BUILD_VEILBOUND_V12_11.bat`.

Generated NBT files are intentionally reproducible from the Python generator and are not committed as 15 MB binary files. The PNG textures are present in the downloadable full-source archive; the GitHub connector cannot directly attach binary release assets. The repository currently stores the generator, validator, build launcher and release docs, not the complete Java/resources tree.

## Release documentation

- [v12.11 release notes](docs/RELEASE_NOTES_V12_11_RU.md)
- [City architecture audit](docs/CITY_ARCHITECTURE_AUDIT_V12_11.md)
- [In-game city checklist](docs/CITY_TEST_CHECKLIST_V12_11_RU.md)
- [Static validation](docs/V12_11_STATIC_VALIDATION.txt)
- [NBT SHA-256 manifest](docs/NBT_SHA256_V12_11.txt)
- [Release status](docs/RELEASE_STATUS_V12_11_RU.md)

Static validation does not replace Minecraft runtime testing. Test in a new world or ungenerated chunks before replacing an existing profile or save.
