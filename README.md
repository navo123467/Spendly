# Spendly for Windows

Spendly runs as a Windows desktop app and keeps expense and budget data on the computer. It does not need an internet connection after installation.

## Build the Windows app

1. Install Python 3.12 or newer on a Windows build machine. Install Inno Setup 6 too if you want a setup wizard.
2. Open PowerShell in this folder and run `./scripts/build_windows.ps1`.
3. The standalone app is created at `dist/Spendly.exe`. When Inno Setup is available, the installer is created at `dist/Spendly-Setup.exe`.

The build downloads Python packages once; the resulting installer and installed app work offline. The Windows WebView2 Runtime is used for the desktop window and is included on current Windows 11 installations. If it is missing on another Windows machine, install the WebView2 Runtime while online.

## Local data

The app creates `expenses.db` and `budgets.db` in `%LOCALAPPDATA%\Spendly`. Uninstalling the app leaves these personal data files in place. To back up data, close Spendly and copy that folder. To restore it, close Spendly and replace the folder contents with the backup.

For development, install packages from `requirements.txt` and run `python src/spendly/app.py`. Development data remains in the project root; the packaged desktop app uses `%LOCALAPPDATA%\Spendly`.

## Project layout

- `src/spendly/` contains the application, desktop entry point, templates, and static assets.
- `scripts/` contains Windows build automation.
- `packaging/` contains the Inno Setup installer definition.
- `dist/` contains generated distributable files; `build/` contains generated packaging intermediates.
