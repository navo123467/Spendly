$ErrorActionPreference = "Stop"
$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Push-Location $projectRoot
try {
    python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed." }

    python -m PyInstaller --noconfirm --clean --onefile --windowed --name Spendly `
        --paths src `
        --workpath build\pyinstaller `
        --distpath dist `
        --specpath build\pyinstaller `
        --add-data "$projectRoot\src\spendly\templates;templates" `
        --add-data "$projectRoot\src\spendly\static;static" `
        src\spendly\desktop.py
    if ($LASTEXITCODE -ne 0) { throw "Spendly.exe build failed." }

    if (Get-Command ISCC.exe -ErrorAction SilentlyContinue) {
        ISCC.exe /O"dist" packaging\installer.iss
        if ($LASTEXITCODE -ne 0) { throw "Windows installer build failed." }
    } else {
        Write-Host "Spendly.exe is in dist. Install Inno Setup to also create Spendly-Setup.exe."
    }
}
finally {
    Pop-Location
}
