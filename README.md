# VEILBOUND 1.3.2

**Current release: v12.12 — Operative Systems Rework**

Minecraft 1.20.1 · Forge 47.4.32 · Java 17 · Gradle 8.10.2

## v12.12 highlights

- Field Tablet is the single UI entry point for operation status, history, specialization, progression and support abilities.
- Four support roles: Defender, Medic, Scout and Engineer. Class numeric IDs remain compatible with v12.11 saves.
- Medic healing field has a 14-block base radius and scales with progression upgrades.
- New non-attacking Infected Operative: crouched movement, custom texture, Speed II on sighting a player and evasive movement.
- At most one Infected Operative can be selected per wave; chance scales by act up to 22%.
- Optional Medic armor bridge accepts exact external ArmorItem IDs in the save's serverconfig file.
- City NBT and world generation from v12.11 are preserved.

## Build and validate

The v12.12 Windows builder is `BUILD_VEILBOUND_V12_12.bat`. Run `python VALIDATE_V12_12.py` first and continue only when it prints `STATIC_VALIDATION_OK`.

Static validation passed: 60 JSON resources, 11 loot tables, five city NBT variants, 41 chests per variant, zero reported errors.

**Limitations:** The current repository contains the release documentation and v12.11 city generator, but not every v12.12 Java/resource binary. The full v12.12 source patch is attached in the related ChatGPT conversation. The GitHub connector does not expose binary Release Asset uploads. Forge compilation and Minecraft runtime testing still need to be completed locally with Java 17.

## Release documentation

- [v12.12 release notes](docs/RELEASE_NOTES_V12_12_RU.md)
- [v12.12 test checklist](docs/V12_12_TEST_CHECKLIST_RU.md)
- [v12.12 static validation](docs/V12_12_STATIC_VALIDATION.txt)
- [Patch contents](docs/V12_12_PATCH_CONTENTS.md)
