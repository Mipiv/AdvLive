Set shell = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
folder = fs.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = folder
On Error Resume Next
shell.Run "pyw.exe -3 """ & folder & "\advlive.pyw""", 0, False
If Err.Number <> 0 Then
 Err.Clear
 shell.Run "pythonw.exe """ & folder & "\advlive.pyw""", 0, False
 If Err.Number <> 0 Then MsgBox "Install Python 3 from python.org (with Tcl/Tk), then start AdvLive again.", 48, "AdvLive"
End If
