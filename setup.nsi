Unicode true
Name "AdvLive Studio"
OutFile "AdvLive-Studio-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\AdvLive Studio"
InstallDirRegKey HKCU "Software\AdvLive Studio" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
Icon "icon.ico"
UninstallIcon "icon.ico"
VIProductVersion "1.3.0.0"
VIAddVersionKey "ProductName" "AdvLive Studio"
VIAddVersionKey "FileDescription" "AdvLive Studio Setup"
VIAddVersionKey "CompanyName" "Zelveex"
VIAddVersionKey "LegalCopyright" "Copyright Zelveex"
VIAddVersionKey "FileVersion" "1.3.0"
Page components
Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Section "AdvLive Studio (required)" SEC_APP
 SectionIn RO
 SetOutPath "$INSTDIR"
 File /r "dist\AdvLive\*"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 WriteRegStr HKCU "Software\AdvLive Studio" "InstallDir" "$INSTDIR"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio" "DisplayName" "AdvLive Studio"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio" "DisplayVersion" "1.3.0-alpha"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio" "Publisher" "Zelveex"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio" "DisplayIcon" "$INSTDIR\AdvLive.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio" "UninstallString" '$\"$INSTDIR\Uninstall.exe$\"'
 WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio" "NoModify" 1
 WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio" "NoRepair" 1
 CreateDirectory "$SMPROGRAMS\AdvLive Studio"
 CreateShortcut "$SMPROGRAMS\AdvLive Studio\AdvLive Studio.lnk" "$INSTDIR\AdvLive.exe"
 CreateShortcut "$SMPROGRAMS\AdvLive Studio\Uninstall.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd
Section "Desktop shortcut"
 CreateShortcut "$DESKTOP\AdvLive Studio.lnk" "$INSTDIR\AdvLive.exe"
SectionEnd
Section "Uninstall"
 Delete "$DESKTOP\AdvLive Studio.lnk"
 Delete "$SMPROGRAMS\AdvLive Studio\AdvLive Studio.lnk"
 Delete "$SMPROGRAMS\AdvLive Studio\Uninstall.lnk"
 RMDir "$SMPROGRAMS\AdvLive Studio"
 Delete "$INSTDIR\AdvLive.exe"
 RMDir /r "$INSTDIR\_internal"
 Delete "$INSTDIR\Uninstall.exe"
 RMDir "$INSTDIR"
 DeleteRegKey HKCU "Software\AdvLive Studio"
 DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio"
SectionEnd
