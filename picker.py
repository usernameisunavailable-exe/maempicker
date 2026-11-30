import os
import pathlib
import subprocess
import sys
import re
import yaml
from ui import run_gui

maems = []

def list_files_recursive(path='.'):
    for entry in os.listdir(path):
        full_path = os.path.join(path, entry)
        if os.path.isdir(full_path):
            list_files_recursive(full_path)
        else:
            maems.append(full_path)

def read_config():
    with open("config.yaml") as file:
        return yaml.safe_load(file)

def search(whatto):
    results = []
    for i in maems:
        if re.search((whatto), i, re.IGNORECASE):
            results.append(i)
    return results

def pick(path):
    if sys.platform.startswith("linux"):
        uri = pathlib.Path(path).resolve().as_uri()
        if os.environ.get("WAYLAND_DISPLAY"):
            subprocess.run(["wl-copy", "--type", "text/uri-list"], input=uri + "\n", text=True, check=True)
        else:
            subprocess.run(["xclip", "-selection", "clipboard", "-t", "text/uri-list", ], input=uri + "\n", text=True, check=True)
    elif sys.platform == "win32":
        subprocess.run(["powershell", "-NoProfile -Command Set-Clipboard -LiteralPath", f"{path}"], check=True)
    elif sys.platform == "darwin":
        print("uhh fuck yall i aint implementing ts for nobody to use it")
    else:
        print("UNKNOWN OS!")
        
print(read_config())
config = read_config()

list_files_recursive(config["storage"]["memes"])

run_gui(maems, search, pick, config["style"])
