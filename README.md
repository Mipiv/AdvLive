# AdvLive Studio 1.4.0 Alpha
Windows desktop advancement tracker. Build with the existing GitHub Actions workflow; the NSIS installer bundles the Python runtime.

## OBS
Use a Text (GDI+) source with Read from file enabled. Copy folder in AdvLive, paste it into the file browser and choose counter.txt. Alternatively create a Browser source with URL http://127.0.0.1:18765/ (local file unchecked). The browser polls twice per second while AdvLive is running. Minecraft progress still updates after game saves; the application does not read live game memory.

## Catalog
Reads the version JAR and enabled data packs. Recipe and technical advancement filtering applies. If the catalog is unresolved, the overlay omits the denominator rather than displaying an estimate; the completed count can also be incomplete in this situation. Exact live registry integration requires an in-game bridge, not included in this release. Settings include language, manual folders, and an anchored setup guide. The application does not modify Minecraft saves.

## Build
Upload root files (including installer-sidebar.bmp) to the existing repository. Run the existing Windows workflow. Download the artifact and extract the installer. Windows installation and OBS behavior require testing.
