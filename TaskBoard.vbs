' TaskBoard launcher -- starts the app (mini bar) with no console window.
' NOTE: Windows Script Host reads .vbs as ANSI, so this file must stay ASCII-only.
'       All Japanese UI lives in the Python side (server.py / setup.py).
Option Explicit
Dim fso, sh, base, py

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)

py = FindPythonW()
If py = "" Then
  MsgBox "Python 3 was not found." & vbCrLf & vbCrLf & _
         "Install Python 3 from https://www.python.org/downloads/" & vbCrLf & _
         "(check ""Add python.exe to PATH"" in the installer), then try again.", _
         16, "TaskBoard"
  WScript.Quit
End If

' server.py = local server + mini bar.
' If it is already running, the new process just tells the running one
' to show its mini bar and exits by itself.
sh.Run """" & py & """ """ & base & "\server.py""", 0, False


' ---- find pythonw.exe (console-less Python) ------------------------------
Function FindPythonW()
  Dim c, p, root
  FindPythonW = ""

  ' 1) pythonw / the py launcher on PATH
  For Each c In Array("pythonw.exe", "pyw.exe")
    p = Which(c)
    If p <> "" Then FindPythonW = p : Exit Function
  Next

  ' 2) per-user install:  %LOCALAPPDATA%\Programs\Python\Python3xx\pythonw.exe
  p = ScanDir(sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python")
  If p <> "" Then FindPythonW = p : Exit Function

  ' 3) machine-wide installs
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
    ' skip the Microsoft Store stubs: they open the Store when Python is absent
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
