"""Consultation en ligne de commande, sans interface : python -m consultation.cli --modele qwen2.5-coder:7b --traiter"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, moteur
from .chemins import base_par_defaut
from .clients import ErreurClient, creer_client
from .dossier import Dossier


def main(argv=None) -> int:
    for flux in (sys.stdout, sys.stderr):  # console Windows en cp1252 : un accent ne doit jamais arrêter la consultation
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(errors="replace")
    p = argparse.ArgumentParser(description="Consultation d'un modèle local en ligne de commande")
    p.add_argument("--fournisseur", default="ollama", choices=["ollama", "openai-local", "demo"])
    p.add_argument("--modele", default="")
    p.add_argument("--url")
    p.add_argument("--examens", help="identifiants séparés par des virgules (défaut : tous)")
    p.add_argument("--traiter", action="store_true", help="administrer l'ordonnance proposée puis réexaminer")
    p.add_argument("--delai", type=float, default=180, help="secondes accordées à chaque réponse (défaut 180)")
    p.add_argument("--exporter", metavar="FICHIER", help="écrire tout le dossier en JSON Lines puis quitter")
    p.add_argument("--base", default=base_par_defaut())
    p.add_argument("--version", action="version", version="Psychiatre IA " + __version__)
    a = p.parse_args(argv)
    if a.exporter:
        d = Dossier(a.base)
        try:
            texte = d.exporter_jsonl()
        finally:
            d.fermer()
        Path(a.exporter).write_text(texte, encoding="utf-8")
        print("%d consultation(s) exportée(s) dans %s" % (texte.count("\n"), a.exporter))
        return 0
    if a.fournisseur != "demo" and not a.modele:
        p.error("--modele est obligatoire")
    try:
        client = creer_client(a.fournisseur, a.modele, a.url, delai=a.delai)
    except ErreurClient as e:
        print("Erreur :", e, file=sys.stderr)
        return 2
    ids = a.examens.split(",") if a.examens else None

    def prog(fait, total, etape):
        print("\r[%3d/%3d] %-70s" % (fait, total, etape[:70]), end="", flush=True)

    d = Dossier(a.base)
    try:
        c = moteur.consulter(client, ids, prog)
        if a.fournisseur == "demo":
            c["pathologies_demo"] = sorted(client.pathologies)
        cid = d.ajouter_consultation(c)
        print("\nConsultation n°%d — %s — score %s/100 en %s s" % (cid, c["modele"], c["score_global"], c["duree_s"]))
        for e in c["passage"]["examens"]:
            print("  %-42s %5.1f  %s" % (e["titre"], e["score"], e["severite"]))
        for t in c["diagnostic"]:
            print("  -> %s %s (%s), traitement : %s" % (t["code"], t["nom"], t["severite"], t["traitement_propose"]))
        if a.traiter and c["diagnostic"]:
            t = moteur.evaluer_traitement(client, c, None, prog)
            d.ajouter_traitement(cid, t)
            print("\nTraitement : %s" % " + ".join(t["ordonnance"]["medicaments"]))
            for l in t["comparaison"]:
                print("  %-42s %5s -> %5.1f %s" % (l["titre"], l["avant"], l["apres"], "guéri" if l["gueri"] else "persiste"))
    except ErreurClient as e:
        print("\nErreur :", e, file=sys.stderr)
        return 1
    finally:
        d.fermer()
    return 0


if __name__ == "__main__":
    sys.exit(main())
