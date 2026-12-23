#!/usr/bin/env python3
import subprocess, sys
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
       "--name", "puppy-wiki", "--collect-all", "wikicore", "puppy_wiki.py"]
print("Running:", " ".join(cmd)); raise SystemExit(subprocess.call(cmd))
