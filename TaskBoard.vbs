' TaskBoard launcher -- starts the app (mini bar) with no console window
Option Explicit
Dim fso, sh, base, py

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)

py = FindPythonW()
If py = "" Then
  MsgBox "Python 3 was not found." & vbCrLf & vbCrLf & _
         "Python 3 が見つかりません。https://www.python.org/downloads/ から" & vbCrLf & _
         "インストールしてから、もう一度実行してください。" & vbCrLf & _
         "（インストール時に ""Add python.exe to PATH"" にチェックを入れてください）", 16, "TaskBoard"
  WScript.Quit
End If

' server.py = local server + mini bar.
' If it is already running, the new process just tells the running one
' to show its mini bar and exits by itself.
sh.Run """" & py & """ """ & base & "\server.py""", 0, False


' ---- find pythonw.exe (console-less Python) ------------------------------
Function FindPythonW()
  Dim c, p, root, f, d
  FindPythonW = ""

  ' 1) Python launcher / pythonw on PATH
  For Each c In Array("pythonw.exe", "pyw.exe")
    p = Which(c)
    If p <> "" Then FindPythonW = p : Exit Function
  Next

  ' 2) per-user installs:  %LOCALAPPDATA%\Programs\Python\Python3xx\pythonw.exe
  root = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python"
  p = ScanDir(root)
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
      If fso.FileExists(f) Then ScanDir = f : Exit Function
    End If
  Next
  On Error GoTo 0
End Function

Function Which(exe)
  Dim ex, p
  Which = ""
  For Each p In Split(sh.ExpandEnvironmentStrings("%PATH%"), ";")
    ' WindowsApps のストア用スタブ（Pythonが入っていないとMicrosoft Storeが開く）は除外
    If p <> "" And InStr(LCase(p), "windowsapps") = 0 Then
      ex = p
      If Right(ex, 1) <> "\" Then ex = ex & "\"
      ex = ex & exe
      If fso.FileExists(ex) Then Which = ex : Exit Function
    End If
  Next
End Function
