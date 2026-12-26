"""Open the local portfolio, reusing an existing instance when possible."""
from pathlib import Path
from urllib.request import urlopen
import json
import os
import subprocess
import sys
import threading
import time
import webbrowser

PORT = 8787
URL = f"http://127.0.0.1:{PORT}/"


def ready():
    try:
        with urlopen(URL + "api/projects/retail", timeout=1.0) as response:
            return json.load(response).get("source") == "UCI Online Retail"
    except (OSError,ValueError,AttributeError):
        return False


def open_browser():
    for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if not os.environ.get(key):
            continue
        chrome = Path(os.environ[key]) / "Google/Chrome/Application/chrome.exe"
        if chrome.is_file():
            subprocess.Popen([str(chrome), URL])
            return
    webbrowser.open_new_tab(URL)


def wait_and_open():
    for _ in range(60):
        time.sleep(.3)
        if ready():
            open_browser()
            return
    print("Open",URL,"when the startup message appears.")


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    if ready():
        if "--check" not in sys.argv:
            open_browser()
    elif "--check" in sys.argv:
        sys.exit(1)
    else:
        import uvicorn
        if "--no-browser" not in sys.argv:
            threading.Thread(target=wait_and_open,daemon=True).start()
        print(f"Keep this window open while exploring {URL}. Press Ctrl+C to stop.")
        uvicorn.run("studio:app",host="127.0.0.1",port=PORT,access_log=False)
