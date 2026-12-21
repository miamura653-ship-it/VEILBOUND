# VEILBOUND v12.12 patch contents

Base required: VEILBOUND 1.3.2 SOURCE v12.11 (Minecraft 1.20.1 / Forge 47.4.32).

The patch updates the operative tablet, four support roles, Medic healing field, optional external armor bridge and a non-attacking evasive Infected Operative. It adds a separate registry for the new Tablet and test spawn egg, so the legacy item catalogue is not replaced.

The patch preserves the v12.11 city NBT, story progression and numeric class IDs.

## Install
1. Make a backup of the v12.11 project and save.
2. Extract the patch ZIP into the v12.11 project root and replace matching files.
3. Delete `src/main/java/com/veilbound/client/KeyMappings.java` if it remains.
4. Run `python VALIDATE_V12_12.py`; require `STATIC_VALIDATION_OK`.
5. On Windows, run `BUILD_VEILBOUND_V12_12.bat` with Java 17.

Forge compilation and Minecraft runtime testing still need to be done locally. Use a separate test profile/world first.
