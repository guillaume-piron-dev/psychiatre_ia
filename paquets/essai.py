"""Essai d'une application construite ou installée : python paquets/essai.py <dossier des exécutables>

Lance vraiment les deux exécutables (consultation de démonstration, puis interface), vérifie les réponses,
l'arrêt par « Quitter » et que rien n'est écrit dans le dossier du programme.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

EXT = ".exe" if sys.platform == "win32" else ""
OUVRIR = urllib.request.build_opener(urllib.request.ProxyHandler({})).open


def verifier(condition, message):
    print(("ok    " if condition else "ÉCHEC ") + message, flush=True)
    if not condition:
        sys.exit(1)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    programmes = Path(sys.argv[1]).resolve()
    attendue = sys.argv[2] if len(sys.argv) > 2 else None
    avant = sorted(str(p) for p in programmes.rglob("*"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        env = dict(os.environ, PSYCHIATRE_DONNEES=tmp)
        cli = str(programmes / ("psychiatre_ia_cli" + EXT))
        r = subprocess.run([cli, "--version"], env=env, capture_output=True, timeout=120)
        version = r.stdout.decode("utf-8", "replace").split()[-1]
        verifier(r.returncode == 0 and (attendue is None or version == attendue), "version " + version)
        r = subprocess.run([cli, "--fournisseur", "demo", "--traiter"], env=env, capture_output=True, timeout=300)
        verifier(r.returncode == 0, "consultation de démonstration en ligne de commande")
        verifier((Path(tmp) / "dossier.sqlite3").is_file(), "dossier écrit dans les données de l'utilisateur")

        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        base = "http://127.0.0.1:%d" % port
        app = subprocess.Popen([str(programmes / ("psychiatre_ia" + EXT)), "--sans-navigateur", "--port", str(port)], env=env)
        try:
            for _ in range(120):
                try:
                    page = OUVRIR(base + "/", timeout=2).read().decode("utf-8")
                    break
                except OSError:
                    if app.poll() is not None:
                        verifier(False, "l'interface s'est arrêtée (code %s)" % app.returncode)
                    time.sleep(0.5)
            else:
                verifier(False, "l'interface répond")
            verifier("Psychiatre IA" in page, "l'interface répond")
            js = OUVRIR(base + "/ui/app.js", timeout=5)
            verifier(js.headers["Content-Type"].startswith("text/javascript"), "script servi avec le bon type")
            verifier(len(json.load(OUVRIR(base + "/api/consultations", timeout=5))) == 1, "consultation relue par l'interface")
            OUVRIR(urllib.request.Request(base + "/api/quitter", b"{}", {"X-Psychiatre": "1"}), timeout=5).read()
            verifier(app.wait(20) == 0, "arrêt par le bouton Quitter")
        finally:
            if app.poll() is None:
                app.kill()
                app.wait()
    verifier(avant == sorted(str(p) for p in programmes.rglob("*")), "rien d'écrit dans le dossier du programme")


main()
