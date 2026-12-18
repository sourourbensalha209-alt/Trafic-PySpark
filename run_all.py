"""Exécution de la chaîne complète ; chaque étape échoue explicitement en cas d'erreur."""
import subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parent
for command in [
    ["src/train.py"],
    ["src/streaming.py","--demo","--reset"],
    ["src/lecture_analytique.py"],
    ["src/visualize.py"],
    ["-m","unittest","discover","-s","tests","-v"]]:
    print("\n>>>",sys.executable,*command,flush=True)
    subprocess.run([sys.executable,*command],cwd=root,check=True)
