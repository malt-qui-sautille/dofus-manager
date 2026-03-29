#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Liste les processus susceptibles d'être Dofus / Dofus Retro.
Lance ce script avec Dofus Retro OUVERT pour voir le nom exact du processus.
"""

import subprocess

result = subprocess.run(
    ["tasklist", "/V", "/FO", "CSV"],
    capture_output=True,
    text=True,
    encoding="cp1252",
    errors="replace"
)
lines = (result.stdout or "").strip().split("\n")[1:]
keywords = ("dofus", "ankama", "retro", "zaap")
print("Processus Dofus/Ankama (lance Dofus Retro avant d'exécuter):\n")
for line in lines:
    if any(kw in line.lower() for kw in keywords):
        parts = line.split('","')
        name = parts[0].strip('"') if parts else ""
        pid = parts[1].strip('"') if len(parts) > 1 else ""
        print(f"  PID {pid:>8}  {name}")
