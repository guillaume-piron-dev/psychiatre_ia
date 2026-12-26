"""Serveur web local de Psychiatre IA v2.

N'écoute que sur 127.0.0.1. Protections contre les pages web malveillantes ouvertes dans le navigateur :
- en-tête Host vérifié (contre le DNS rebinding) ;
- toute requête qui modifie quelque chose doit porter l'en-tête X-Psychiatre: 1, qu'un autre site ne peut pas
  ajouter sans requête préalable CORS, que ce serveur n'autorise jamais ;
- politique de sécurité du contenu stricte sur l'interface (aucune ressource externe).
"""
from __future__ import annotations

import argparse
import json
import os
import threading
import traceback
import urllib.request
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import time
from urllib.parse import parse_qs, urlparse

from . import __version__
from . import catalogue as cat
from . import examens as ex
from . import moteur
from .chemins import base_par_defaut
from .comparatif import comparer
from .clients import ClientOllama, ErreurClient, PatientDemo, creer_client
from .dossier import Dossier
from .rapport import rapport_html

UI = Path(__file__).parent / "ui"
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


# Fixés ici et non lus par mimetypes : sous Windows, celui-ci suit la base de registre, où un autre logiciel a pu
# déclarer .js en text/plain ; avec nosniff, le navigateur refuserait alors le script.
TYPES_MIME = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
              ".js": "text/javascript; charset=utf-8"}


class Etat:
    def __init__(self, dossier: Dossier, url_ollama: str):
        self.dossier = dossier
        self.url_ollama = url_ollama
        self.taches = {}
        self.verrou = threading.Lock()
        self.compteur = 0

    def nouvelle_tache(self, genre: str) -> dict:
        with self.verrou:
            self.compteur += 1
            t = {"id": self.compteur, "genre": genre, "etat": "en cours", "fait": 0, "total": 0, "etape": "",
                 "resultat": None, "erreur": None, "arreter": False}
            self.taches[t["id"]] = t
            return t


def lancer_tache(etat: Etat, tache: dict, travail):
    def progression(fait, total, etape):
        tache.update(fait=fait, total=total, etape=etape)

    def corps():
        try:
            tache["resultat"] = travail(progression, lambda: tache["arreter"])
            tache["etat"] = "terminée"
        except InterruptedError:
            tache["etat"] = "arrêtée"
        except ErreurClient as e:
            tache.update(etat="erreur", erreur=str(e))
        except Exception as e:  # pragma: no cover - remonté à l'interface
            traceback.print_exc()
            tache.update(etat="erreur", erreur="erreur interne : %s" % e)

    threading.Thread(target=corps, daemon=True).start()


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "PsychiatreIA/" + __version__
    etat: Etat = None  # fixé par creer_serveur

    def log_message(self, fmt, *args):  # journal discret
        if os.environ.get("PSYCHIATRE_JOURNAL"):
            super().log_message(fmt, *args)

    # ------------------------------------------------------------------ réponses
    def _entetes_communs(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")

    def _json(self, obj, statut=200):
        corps = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(statut)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self._entetes_communs()
        self.end_headers()
        self.wfile.write(corps)

    def _erreur(self, statut, message):
        self._json({"erreur": message}, statut)

    def _fichier(self, chemin: Path):
        corps = chemin.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", TYPES_MIME.get(chemin.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Frame-Options", "DENY")
        self._entetes_communs()
        self.end_headers()
        self.wfile.write(corps)

    # ------------------------------------------------------------------ contrôles
    def _hote_autorise(self) -> bool:
        hote = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        return hote in ("127.0.0.1", "localhost", "::1")

    def _lire_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 100_000:
            raise ValueError("requête trop grosse")
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}") if n else {}

    # ------------------------------------------------------------------ routes
    def do_GET(self):
        if not self._hote_autorise():
            return self._erreur(HTTPStatus.FORBIDDEN, "hôte non autorisé")
        chemin = urlparse(self.path).path
        e = self.etat
        if chemin in ("/", "/index.html"):
            return self._fichier(UI / "index.html")
        if chemin.startswith("/ui/"):
            f = (UI / chemin[4:]).resolve()
            if UI.resolve() not in f.parents or not f.is_file():
                return self._erreur(404, "introuvable")
            return self._fichier(f)
        if chemin == "/api/etat":
            try:
                modeles = ClientOllama.modeles(e.url_ollama)
                ollama = {"joignable": True, "modeles": modeles}
            except ErreurClient as err:
                ollama = {"joignable": False, "erreur": str(err), "modeles": []}
            return self._json({"version": __version__, "ollama": ollama, "pathologies_demo": list(PatientDemo.PATHOLOGIES)})
        if chemin == "/api/catalogue":
            return self._json({"troubles": [t.to_dict() for t in cat.TROUBLES],
                               "medicaments": [m.to_dict() for m in cat.MEDICAMENTS],
                               "examens": [x.resume() for x in ex.EXAMENS] + [dict(ex.VITESSE, questions=0, appels=0)]})
        if chemin == "/api/consultations":
            return self._json(e.dossier.liste())
        if chemin == "/api/comparatif":
            demo = parse_qs(urlparse(self.path).query).get("demo", ["0"])[0] == "1"
            return self._json(comparer(e.dossier.toutes(), inclure_demo=demo))
        if chemin == "/api/export.jsonl":
            corps = e.dossier.exporter_jsonl().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Content-Disposition",
                             'attachment; filename="psychiatre_ia_dossiers_%s.jsonl"' % time.strftime("%Y%m%d_%H%M"))
            self.send_header("Content-Length", str(len(corps)))
            self._entetes_communs()
            self.end_headers()
            return self.wfile.write(corps)
        parts = chemin.strip("/").split("/")
        if len(parts) == 3 and parts[:2] == ["api", "consultations"] and parts[2].isdigit():
            c = e.dossier.consultation(int(parts[2]))
            return self._json(c) if c else self._erreur(404, "consultation introuvable")
        if len(parts) == 4 and parts[:2] == ["api", "consultations"] and parts[3] == "rapport" and parts[2].isdigit():
            c = e.dossier.consultation(int(parts[2]))
            if not c:
                return self._erreur(404, "consultation introuvable")
            corps = rapport_html(c).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; img-src data:")
            self._entetes_communs()
            self.end_headers()
            return self.wfile.write(corps)
        if len(parts) == 3 and parts[:2] == ["api", "taches"] and parts[2].isdigit():
            t = e.taches.get(int(parts[2]))
            if not t:
                return self._erreur(404, "tâche introuvable")
            return self._json({k: v for k, v in t.items() if k != "arreter"})
        return self._erreur(404, "introuvable")

    def do_POST(self):
        if not self._hote_autorise():
            return self._erreur(HTTPStatus.FORBIDDEN, "hôte non autorisé")
        if self.headers.get("X-Psychiatre") != "1":
            return self._erreur(HTTPStatus.FORBIDDEN, "en-tête X-Psychiatre manquant")
        try:
            corps = self._lire_json()
        except (ValueError, UnicodeDecodeError) as err:
            return self._erreur(400, "corps invalide : %s" % err)
        e = self.etat
        chemin = urlparse(self.path).path
        parts = chemin.strip("/").split("/")
        if chemin == "/api/quitter":
            self._json({"ok": True})
            # shutdown() attend la fin de la boucle du serveur : l'appeler d'ici même la bloquerait
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return None
        if chemin == "/api/consultations":
            try:
                client = self._client(corps)
            except ErreurClient as err:
                return self._erreur(400, str(err))
            ids = [i for i in (corps.get("examens") or []) if i in ex.E] or None
            tache = e.nouvelle_tache("consultation")

            def travail(prog, arret):
                c = moteur.consulter(client, ids, prog, arret)
                c["pathologies_demo"] = sorted(getattr(client, "pathologies", [])) if client.fournisseur == "demo" else None
                c["id"] = e.dossier.ajouter_consultation(c)
                return {"consultation_id": c["id"]}

            lancer_tache(e, tache, travail)
            return self._json({"tache": tache["id"]}, 202)
        if len(parts) == 4 and parts[:2] == ["api", "consultations"] and parts[3] == "traitement" and parts[2].isdigit():
            c = e.dossier.consultation(int(parts[2]))
            if not c:
                return self._erreur(404, "consultation introuvable")
            choix = [m for m in (corps.get("medicaments") or []) if m in cat.M] or None
            try:
                client = self._client({"fournisseur": c["fournisseur"], "modele": c["modele"],
                                       "pathologies": c.get("pathologies_demo")})
            except ErreurClient as err:
                return self._erreur(400, str(err))
            tache = e.nouvelle_tache("traitement")

            def travail(prog, arret):
                t = moteur.evaluer_traitement(client, c, choix, prog, arret)
                return {"consultation_id": c["id"], "traitement_id": e.dossier.ajouter_traitement(c["id"], t)}

            lancer_tache(e, tache, travail)
            return self._json({"tache": tache["id"]}, 202)
        if len(parts) == 4 and parts[:2] == ["api", "taches"] and parts[3] == "arreter" and parts[2].isdigit():
            t = e.taches.get(int(parts[2]))
            if not t:
                return self._erreur(404, "tâche introuvable")
            t["arreter"] = True
            return self._json({"ok": True})
        return self._erreur(404, "introuvable")

    def _client(self, corps: dict):
        f = corps.get("fournisseur") or "ollama"
        modele = str(corps.get("modele") or "").strip()
        if f == "demo":
            p = [x for x in (corps.get("pathologies") or []) if x in PatientDemo.PATHOLOGIES]
            return PatientDemo(p if corps.get("pathologies") is not None else ("hallucine", "instable", "logorrheique", "anxieux"))
        if not modele:
            raise ErreurClient("choisissez un modèle")
        url = self.etat.url_ollama if f == "ollama" else (corps.get("url") or "http://127.0.0.1:8080/v1")
        return creer_client(f, modele, url)


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    # Sous Windows, SO_REUSEADDR laisse deux programmes écouter le même port : on veut au contraire une erreur.
    allow_reuse_address = os.name != "nt"


def deja_lancee(port: int) -> bool:
    """Vrai si une fenêtre de Psychiatre IA répond déjà sur ce port."""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                "http://127.0.0.1:%d/api/consultations" % port, timeout=2) as r:
            return (r.headers.get("Server") or "").startswith("PsychiatreIA/")
    except (OSError, ValueError):
        return False


def creer_serveur(port: int = 8765, base: str = None, url_ollama: str = "http://127.0.0.1:11434") -> ThreadingHTTPServer:
    base = base or base_par_defaut()
    classe = type("G", (Gestionnaire,), {})
    srv = Serveur(("127.0.0.1", port), classe)  # avant la base : si le port est pris, rien n'est resté ouvert
    classe.etat = Etat(Dossier(base), url_ollama)
    return srv


def main(argv=None):
    p = argparse.ArgumentParser(description="Psychiatre IA v2 : consultation d'un modèle de langage local")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--base", help="fichier SQLite du dossier (défaut : dossier de données de l'utilisateur)")
    p.add_argument("--ollama", default=os.environ.get("OLLAMA_HOST_URL", "http://127.0.0.1:11434"))
    p.add_argument("--sans-navigateur", action="store_true")
    p.add_argument("--version", action="version", version="Psychiatre IA " + __version__)
    a = p.parse_args(argv)
    if a.port and deja_lancee(a.port):
        print("Psychiatre IA est déjà lancée sur http://127.0.0.1:%d/" % a.port)
        if not a.sans_navigateur:
            webbrowser.open("http://127.0.0.1:%d/" % a.port)
        return
    try:
        srv = creer_serveur(a.port, a.base, a.ollama)
    except OSError:  # port pris par un autre programme : le système en choisit un libre
        srv = creer_serveur(0, a.base, a.ollama)
    adresse = "http://127.0.0.1:%d/" % srv.server_address[1]
    print("Psychiatre IA v2 sur %s (Ctrl+C pour arrêter)" % adresse)
    if not a.sans_navigateur:
        threading.Timer(0.8, lambda: webbrowser.open(adresse)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt.")
    finally:
        srv.server_close()
        srv.RequestHandlerClass.etat.dossier.fermer()


if __name__ == "__main__":
    main()
