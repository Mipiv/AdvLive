# AdvLive Studio — installer build

Windows x64 classic NSIS installer. Python and Tkinter are bundled using PyInstaller; users do not install Python separately. No PowerShell wrapper or execution policy bypass. The installer and app use icon.ico. Settings and OBS output remain in LocalAppData/AdvLive after uninstall.

Upload these files, including .github/workflows/windows.yml, to a GitHub repository. In Actions choose Build AdvLive installer and Run workflow. Download the artifact named AdvLive-Studio-Installer and extract the generated EXE. Publish that EXE as the release asset, not this source archive. The GitHub artifact itself is a ZIP for transport only.

Build and Windows installation have not been tested here. The installer is unsigned. The app tracks saved advancement progress, not instantaneous game events.
