param(
    [string]$Target = (Get-Location).Path
)
$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
python "$ScriptDir\cli\opus56.py" init "$Target"
python "$ScriptDir\cli\opus56.py" audit "$Target"
