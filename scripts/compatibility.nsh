!include "WinVer.nsh"

; electron-builder checks x64 before customInit. Windows 10 and 11 both use NT 10.
!macro customInit
  ${IfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "FarmPulses requires 64-bit Windows 10 or Windows 11." /SD IDOK
    SetErrorLevel 1150
    Quit
  ${EndIf}
!macroend
