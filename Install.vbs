' TaskBoard setup -- run this once after downloading.
' It opens the setup window (setup.py): desktop shortcut and auto-start.
' NOTE: Windows Script Host reads .vbs as ANSI, so this file must stay ASCII-only.
Option Explicit
Dim fso, sh, base, py

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)

py = FindPythonW()
If py = "" Then
  MsgBox "Python 3 was not found." & vbCrLf & vbCrLf & _
         "Install Python 3 from https://www.python.org/downloads/" & vbCrLf & _
         "(check ""Add python.exe to PATH"" in the installer), then run this again.", _
         16, "TaskBoard"
  WScript.Quit
End If

sh.Run """" & py & """ """ & base & "\setup.py""", 0, False


' ---- find pythonw.exe (console-less Python) ------------------------------
Function FindPythonW()
  Dim c, p, root
  FindPythonW = ""
  For Each c In Array("pythonw.exe", "pyw.exe")
    p = Which(c)
    If p <> "" Then FindPythonW = p : Exit Function
  Next
  p = ScanDir(sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python")
  If p <> "" Then FindPythonW = p : Exit Function
  For Each root In Array(sh.ExpandEnvironmentStrings("%ProgramFiles%"), _
                         sh.ExpandEnvironmentStrings("%ProgramFiles(x86)%"), "C:\")
    p = ScanDir(root)
    If p <> "" Then FindPythonW = p : Exit Function
  Next
End Function

Function ScanDir(root)
  Dim f, d
  ScanDir = ""
  If Not fso.FolderExists(root) Then Exit Function
  On Error Resume Next
  For Each d In fso.GetFolder(root).SubFolders
    If LCase(Left(d.Name, 6)) = "python" Then
      f = d.Path & "\pythonw.exe"
      If fso.FileExists(f) Then
        ScanDir = f
        Exit Function
      End If
    End If
  Next
  On Error GoTo 0
End Function

Function Which(exe)
  Dim ex, p
  Which = ""
  For Each p In Split(sh.ExpandEnvironmentStrings("%PATH%"), ";")
    If p <> "" And InStr(LCase(p), "windowsapps") = 0 Then
      ex = p
      If Right(ex, 1) <> "\" Then ex = ex & "\"
      ex = ex & exe
      If fso.FileExists(ex) Then
        Which = ex
        Exit Function
      End If
    End If
  Next
End Function
