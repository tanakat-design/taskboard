' Add / remove TaskBoard from Windows startup (run this file to toggle)
Option Explicit
Dim fso, sh, base, startup, lnkPath, lnk

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)
startup = sh.SpecialFolders("Startup")
lnkPath = startup & "\TaskBoard.lnk"

If fso.FileExists(lnkPath) Then
  fso.DeleteFile lnkPath
  MsgBox "TaskBoard will NO LONGER start with Windows." & vbCrLf & vbCrLf & _
         "Windows起動時の自動起動を解除しました。", 64, "TaskBoard"
Else
  Set lnk = sh.CreateShortcut(lnkPath)
  lnk.TargetPath = "wscript.exe"
  lnk.Arguments = """" & base & "\TaskBoard.vbs"""
  lnk.WorkingDirectory = base
  lnk.IconLocation = base & "\TaskBoard.ico,0"
  lnk.Description = "TaskBoard"
  lnk.Save
  MsgBox "TaskBoard will start automatically with Windows." & vbCrLf & vbCrLf & _
         "Windows起動時に自動で立ち上がるようにしました。" & vbCrLf & _
         "（同じファイルをもう一度実行すると解除できます）", 64, "TaskBoard"
End If
