"""Emplacement du dossier médical selon la façon dont l'application est lancée.

- depuis les sources : donnees/ à côté du code ;
- installée (exécutable) : dossier de données de l'utilisateur, car le dossier d'installation peut être
  en lecture seule et sera remplacé à la prochaine mise à jour ;
- PSYCHIATRE_DONNEES l'emporte toujours.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def dossier_donnees() -> Path:
    choix = os.environ.get("PSYCHIATRE_DONNEES")
    if choix:
        return Path(choix).expanduser()
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent.parent / "donnees"
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "PsychiatreIA"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "PsychiatreIA"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "psychiatre_ia"


def base_par_defaut() -> str:
    return str(dossier_donnees() / "dossier.sqlite3")
