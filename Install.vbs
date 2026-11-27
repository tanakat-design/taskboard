' TaskBoard installer -- creates a desktop shortcut (run this once after download)
Option Explicit
Dim fso, sh, base, desk, lnkPath, lnk, ans

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)
desk = sh.SpecialFolders("Desktop")
lnkPath = desk & "\タスクボード.lnk"

Set lnk = sh.CreateShortcut(lnkPath)
lnk.TargetPath = "wscript.exe"
lnk.Arguments = """" & base & "\TaskBoard.vbs"""
lnk.WorkingDirectory = base
lnk.IconLocation = base & "\TaskBoard.ico,0"
lnk.Description = "タスク管理と日次進捗レポート"
lnk.Save

ans = MsgBox("デスクトップに「タスクボード」のショートカットを作成しました。" & vbCrLf & vbCrLf & _
             "Windows の起動時に自動で立ち上げますか？" & vbCrLf & _
             "（あとから Startup-Toggle.vbs でいつでも切り替えられます）", _
             vbYesNo + vbQuestion, "TaskBoard")

If ans = vbYes Then
  Dim sp, slnk
  sp = sh.SpecialFolders("Startup") & "\TaskBoard.lnk"
  Set slnk = sh.CreateShortcut(sp)
  slnk.TargetPath = "wscript.exe"
  slnk.Arguments = """" & base & "\TaskBoard.vbs"""
  slnk.WorkingDirectory = base
  slnk.IconLocation = base & "\TaskBoard.ico,0"
  slnk.Description = "TaskBoard"
  slnk.Save
  MsgBox "自動起動を設定しました。", 64, "TaskBoard"
End If

' そのまま起動
sh.Run """" & base & "\TaskBoard.vbs""", 0, False
