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
    config_path = pathlib.Path(__file__).resolve().parent / "config.yaml"
    with open(config_path) as file:
        return yaml.safe_load(file)

def search(whatto):
    try:
        pattern = re.compile(whatto, re.IGNORECASE)
        return [i for i in maems if pattern.search(i)]
    except re.error:
        needle = whatto.lower()
        return [i for i in maems if needle in i.lower()]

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
        
config = read_config()

list_files_recursive(config["storage"]["memes"])

run_gui(maems, search, pick, config["style"])
