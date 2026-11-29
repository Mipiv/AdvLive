# AdvLive Studio 1.3.0 alpha
Windows desktop advancement tracker for OBS. Build using GitHub Actions (windows.yml). The NSIS installer bundles Python/Tkinter via PyInstaller; users need no extra runtime.

- English, Russian and Ukrainian interface and setup wizard.
- Dark teal workspace and transparent multi-size trophy icon.
- Automatically searches common Minecraft launcher directories; optional custom folder and JAR override.
- Counts displayed advancement definitions from installed Minecraft JAR and enabled world packs, excluding recipe unlocks and deduplicating IDs. Rechecks catalog every 15 seconds; reads completed progress from saves.
- A tilde denotes an incomplete estimated catalog (e.g. mod resources). Runtime-generated resources may not be counted. Saved world selection is based on modification time, not active process detection.
- OBS: copy the counter.txt path, add Text (GDI+), enable Read from file. Keep the app running.

Build: upload six root files to the existing repository and run Build AdvLive installer. Download artifact and extract setup EXE. Windows runtime has not been tested for this update. No network requests or telemetry in the app.
