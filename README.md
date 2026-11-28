# AdvLive Desktop 1.1.0-alpha

A graphical Minecraft Java advancement tracker for OBS. Windows, Minecraft 1.21.11. The optional AdvLive datapack is not required for tracking.

## Run
1. Install Python 3.11+ from https://www.python.org/downloads/windows/ with Tcl/Tk and the Python launcher enabled. No pip packages are needed.
2. Extract this archive. Double-click `Start-AdvLive.vbs` or `advlive.pyw`. The application runs in a window, not a command prompt. The VBS launcher only starts local Python; inspect it in Notepad if desired.
3. The newest detected world is selected by default. Use Settings > Add folder for portable or custom launcher installations. Choose a player UUID if the world has several.
4. In OBS add Text (GDI+), enable Read from file, and paste the path from Copy OBS file path. Keep AdvLive running.

The app scans common official launcher, Prism, MultiMC, PolyMC, Modrinth and other instance locations. It ranks worlds by saved level/session-lock modification times, not by live launcher process detection. You can disable auto-selection. Use Settings > Browse JAR if the matching game JAR is not discovered. Output is stored in `%LOCALAPPDATA%/AdvLive/counter.txt` and settings in `settings.json`.

The catalog reads vanilla definitions from the local game JAR and enabled world packs from `level.dat`, in loading order. It merges overridden IDs and handles common pack filters and overlays for 1.21.11. Counts use completed saved IDs intersected with the catalog. Recipe IDs and definitions without display metadata are excluded by default; hidden display advancements remain included. Optional technical counting includes definitions without display metadata. Unresolved packs trigger an unknown total. Custom runtime/mod registries, some pack overlay/regex edge cases and invalid definitions are not fully modeled. No remote servers. Updates follow game saves, not achievement toasts. Catalog refresh is every 15 seconds; progress is polled approximately every 1.5 seconds. No manual goal.

## Build a standalone Windows executable
On Windows, install PyInstaller (`py -m pip install pyinstaller`) and run `py -m PyInstaller --noconsole --onefile --name AdvLive --add-data "icon.png;." advlive.pyw`. Output is `dist/AdvLive.exe`. This build is optional; the supplied archive contains Python source, not a compiled executable. Windows runtime and OBS still need testing.

## Privacy
Local read-only Minecraft inspection. No network requests, no world edits. Output and settings are written to the local app directory only.
