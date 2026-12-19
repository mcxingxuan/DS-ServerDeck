# 在 Windows 上打成单文件 exe（PowerShell，项目根目录执行）
# 前置：Python 3.10+，且 python -m venv 可用
param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".venv")) {
    & $Python -m venv .venv
}
$py = Join-Path $root ".venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -r requirements.txt "pyinstaller>=6.10" requests

& $py tools\make_icon.py build

& $py -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name "Dazzling Shadow Server Deck" `
    --icon "build\mc-server-deck.ico" `
    --version-file "tools\version_info.txt" `
    --add-data "app/assets;app/assets" `
    --collect-submodules app `
    --distpath dist --workpath build\pyi `
    launcher.py

Write-Output "产物：$root\dist\Dazzling Shadow Server Deck.exe"