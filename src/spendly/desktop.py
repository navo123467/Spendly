"""Windows desktop entry point for Spendly."""

import os
import socket
import sys
import threading
from pathlib import Path

import webview
from werkzeug.serving import make_server


def main():
    if sys.platform == "win32":
        from winreg import HKEY_CURRENT_USER, OpenKey, QueryValueEx

        try:
            with OpenKey(HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                local_data = QueryValueEx(key, "Local AppData")[0]
                local_data = os.path.expandvars(local_data)
        except OSError:
            local_data = os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
    else:
        local_data = os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))

    data_directory = Path(local_data) / "Spendly"
    data_directory.mkdir(parents=True, exist_ok=True)
    os.environ["SPENDLY_DATA_DIR"] = str(data_directory)

    from app import app

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    server = make_server("127.0.0.1", port, app, threaded=True)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    try:
        webview.create_window("Spendly", f"http://127.0.0.1:{port}", width=1280, height=850, min_size=(900, 620))
        webview.start()
    finally:
        server.shutdown()
        server_thread.join(timeout=3)


if __name__ == "__main__":
    main()
