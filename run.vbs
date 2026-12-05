Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

appDir = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = appDir

venvPyw = appDir & "\.venv\Scripts\pythonw.exe"
mainPy = appDir & "\main.py"

If fso.FileExists(venvPyw) Then
    shell.Run Chr(34) & venvPyw & Chr(34) & " " & Chr(34) & mainPy & Chr(34), 0, False
Else
    ' Try Windows Python Launcher (pyw) first, fallback to pythonw
    On Error Resume Next
    shell.Run "pyw " & Chr(34) & mainPy & Chr(34), 0, False
    If Err.Number <> 0 Then
        Err.Clear
        shell.Run "pythonw " & Chr(34) & mainPy & Chr(34), 0, False
        If Err.Number <> 0 Then
            MsgBox "Python not found. Please run Setup_And_Run.bat first.", 48, "FocusFlow"
        End If
    End If
    On Error GoTo 0
End If