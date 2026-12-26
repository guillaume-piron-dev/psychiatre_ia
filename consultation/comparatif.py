"""Comparaison des modèles : la dernière consultation de chaque modèle, examen par examen."""
from __future__ import annotations

from typing import Iterable, List, Optional


def _debit(passage: dict) -> Optional[float]:
    j, s = passage.get("jetons"), passage.get("secondes")
    return round(j / s, 1) if j and s else None


def _dernier_traitement(c: dict) -> Optional[dict]:
    tr = c.get("traitements") or []
    if not tr:
        return None
    t = tr[-1]
    lignes = t.get("comparaison") or []
    gains = [l["evolution"] for l in lignes if l.get("evolution") is not None]
    return {"medicaments": t["ordonnance"]["medicaments"], "vises": len(lignes),
            "gueris": sum(1 for l in lignes if l.get("gueri")),
            "gain_moyen": round(sum(gains) / len(gains), 1) if gains else None}


def comparer(consultations: Iterable[dict], inclure_demo: bool = False) -> dict:
    """« meilleurs » reste vide quand tous les modèles ont la même note (rien à départager).

    consultations : dicts complets (avec « id » et « traitements »), dans l'ordre des identifiants.

    Garde la plus récente par modèle ; les patients de démonstration sont exclus sauf demande.
    """
    dernieres = {}
    for c in consultations:
        demo = c.get("fournisseur") == "demo"
        if demo and not inclure_demo:
            continue
        dernieres["patient de démonstration" if demo else c["modele"]] = c
    modeles: List[dict] = []
    ordre, infos = [], {}
    for nom, c in dernieres.items():
        p = c["passage"]
        for e in p["examens"]:
            if e["examen"] not in infos:
                infos[e["examen"]] = {"titre": e["titre"], "trouble": e["trouble"], "seuil": e.get("seuil", 80)}
                ordre.append(e["examen"])
        modeles.append({"modele": nom, "consultation_id": c["id"], "date": c["date"], "fournisseur": c["fournisseur"],
                        "score": c["score_global"], "debit": _debit(p), "duree_s": c.get("duree_s"),
                        "appels": p.get("appels"), "examens": {e["examen"]: e["score"] for e in p["examens"]},
                        "troubles": [d["code"] for d in c["diagnostic"]],
                        "traitement": _dernier_traitement(c)})
    modeles.sort(key=lambda m: (-m["score"], m["modele"]))
    lignes = []
    for i in ordre:
        scores = {m["modele"]: m["examens"].get(i) for m in modeles}
        valeurs = [v for v in scores.values() if v is not None]
        haut = max(valeurs) if valeurs else None
        lignes.append(dict(infos[i], examen=i, scores=scores,
                           meilleurs=[k for k, v in scores.items() if v is not None and v == haut and len(set(valeurs)) > 1]))
    return {"modeles": modeles, "examens": lignes}
