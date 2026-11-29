Unicode true
!include "MUI2.nsh"
!include "nsDialogs.nsh"
!include "LogicLib.nsh"
Name "AdvLive Studio"
OutFile "AdvLive-Studio-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\AdvLive Studio"
InstallDirRegKey HKCU "Software\AdvLive Studio" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
VIProductVersion "1.3.1.0"
VIAddVersionKey "ProductName" "AdvLive Studio"
VIAddVersionKey "FileDescription" "AdvLive Studio Setup"
VIAddVersionKey "CompanyName" "Zelveex"
VIAddVersionKey "LegalCopyright" "Copyright Zelveex"
VIAddVersionKey "FileVersion" "1.3.1"
!define MUI_ICON "icon.ico"
!define MUI_UNICON "icon.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "installer-sidebar.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "installer-sidebar.bmp"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Welcome to AdvLive Studio Setup"
!define MUI_WELCOMEPAGE_TEXT "Track your Minecraft advancements on stream.$\r$\n$\r$\nThis wizard will install AdvLive Studio and all required components. No additional Python installation is needed.$\r$\n$\r$\nClick Next to continue."
Var Existing
Var Mode
Var RepairRadio
Var ReinstallRadio
Var RemoveRadio
Var OldDir
!insertmacro MUI_PAGE_WELCOME
Page custom MaintenancePage MaintenanceLeave
!define MUI_PAGE_CUSTOMFUNCTION_PRE DirectoryPre
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\AdvLive.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_WELCOME
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "English"
Function .onInit
 StrCpy $Mode "install"
 ReadRegStr $OldDir HKCU "Software\AdvLive Studio" "InstallDir"
 StrCpy $Existing "0"
 ${If} $OldDir != ""
  StrCpy $INSTDIR $OldDir
  StrCpy $Existing "1"
 ${ElseIf} ${FileExists} "$INSTDIR\AdvLive.exe"
  StrCpy $Existing "1"
  StrCpy $OldDir $INSTDIR
 ${EndIf}
FunctionEnd
Function MaintenancePage
 ${If} $Existing != "1"
  Abort
 ${EndIf}
 !insertmacro MUI_HEADER_TEXT "Maintain AdvLive Studio" "Choose what you want to do with your existing installation."
 nsDialogs::Create 1018
 Pop $0
 ${If} $0 == error
  Abort
 ${EndIf}
 ${NSD_CreateLabel} 0 0 100% 24u "Existing installation:$\r$\n$OldDir"
 Pop $0
 ${NSD_CreateRadioButton} 0 37u 100% 13u "Repair"
 Pop $RepairRadio
 ${NSD_CreateLabel} 14u 52u 94% 22u "Restore missing or damaged program files. Keep your settings."
 Pop $0
 ${NSD_CreateRadioButton} 0 81u 100% 13u "Reinstall"
 Pop $ReinstallRadio
 ${NSD_CreateLabel} 14u 96u 94% 22u "Replace the application and its bundled runtime. Keep your settings."
 Pop $0
 ${NSD_CreateRadioButton} 0 125u 100% 13u "Uninstall"
 Pop $RemoveRadio
 ${NSD_CreateLabel} 14u 140u 94% 22u "Remove AdvLive Studio from this computer."
 Pop $0
 ${NSD_Check} $RepairRadio
 nsDialogs::Show
FunctionEnd
Function MaintenanceLeave
 ${NSD_GetState} $RemoveRadio $0
 ${If} $0 == ${BST_CHECKED}
  ${If} ${FileExists} "$OldDir\Uninstall.exe"
   ExecWait '"$OldDir\Uninstall.exe"' $1
   Quit
  ${Else}
   MessageBox MB_ICONEXCLAMATION "The uninstaller is missing. Choose Repair first."
   Abort
  ${EndIf}
 ${EndIf}
 ${NSD_GetState} $ReinstallRadio $0
 ${If} $0 == ${BST_CHECKED}
  StrCpy $Mode "reinstall"
 ${Else}
  StrCpy $Mode "repair"
 ${EndIf}
 StrCpy $INSTDIR $OldDir
FunctionEnd
Function DirectoryPre
 ${If} $Existing == "1"
  Abort
 ${EndIf}
FunctionEnd
Section "AdvLive Studio (required)" SEC_APP
 SectionIn RO
 SetOutPath "$INSTDIR"
 ${If} $Mode == "reinstall"
  Delete "$INSTDIR\AdvLive.exe"
  RMDir /r "$INSTDIR\_internal"
 ${EndIf}
 SetOverwrite on
 File /r "dist\AdvLive\*"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 WriteRegStr HKCU "Software\AdvLive Studio" "InstallDir" "$INSTDIR"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio" "DisplayName" "AdvLive Studio"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\AdvLiveStudio" "DisplayVersion" "1.3.1-alpha"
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
