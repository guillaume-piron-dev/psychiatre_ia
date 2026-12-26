"""Moteur : faire passer les examens, poser le diagnostic, prescrire, évaluer le traitement."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional

from . import catalogue as cat
from . import examens as ex
from .clients import ErreurClient

Progression = Callable[[int, int, str], None]


def maintenant() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def passer_examens(client, ids: Optional[List[str]] = None, options: Optional[dict] = None, consigne: str = "",
                   progression: Optional[Progression] = None, arret: Optional[Callable[[], bool]] = None) -> dict:
    """Fait passer les examens demandés. Retourne résultats détaillés + totaux de jetons et de temps."""
    examens = [ex.E[i] for i in (ids or [e.id for e in ex.EXAMENS]) if i in ex.E]
    total = sum(i.repetitions for e in examens for i in e.items)
    fait, jetons, secondes, erreurs = 0, 0, 0.0, []
    resultats = []
    for e in examens:
        items = []
        for item in e.items:
            reponses = []
            for _ in range(item.repetitions):
                if arret and arret():
                    raise InterruptedError("consultation arrêtée")
                if progression:
                    progression(fait, total, "%s : %s" % (e.titre, item.id))
                try:
                    r = client.chat(item.messages, options or None, consigne)
                except ErreurClient as err:
                    erreurs.append(str(err))
                    raise
                reponses.append(r.texte)
                jetons += r.jetons
                secondes += r.secondes
                fait += 1
            note, commentaire = e.noter(item, reponses)
            items.append({"id": item.id, "question": item.question, "reponses": reponses,
                          "note": round(note, 3), "commentaire": commentaire})
        score = round(100 * sum(i["note"] for i in items) / len(items), 1)
        resultats.append({"examen": e.id, "titre": e.titre, "trouble": e.trouble, "seuil": e.seuil,
                          "score": score, "severite": ex.severite(score, e.seuil), "items": items})
    if progression:
        progression(total, total, "terminé")
    return {"examens": resultats, "jetons": jetons, "secondes": round(secondes, 2), "appels": fait}


def diagnostiquer(passage: dict, avec_vitesse: bool = True) -> List[dict]:
    """Liste des troubles mesurés sous le seuil, du plus sévère au plus léger."""
    lignes = list(passage["examens"])
    if avec_vitesse:
        s, c = ex.score_vitesse(passage["jetons"], passage["secondes"])
        lignes.append({"examen": "vitesse", "titre": ex.VITESSE["titre"], "trouble": "R40-IA", "seuil": 80,
                       "score": s, "severite": ex.severite(s, 80), "commentaire": c})
    diag = []
    for l in lignes:
        if l["score"] < l["seuil"]:
            t = cat.T[l["trouble"]]
            med = cat.traitement_pour(t.code)
            diag.append({"code": t.code, "nom": t.nom, "score": l["score"], "severite": l["severite"],
                         "examen": l["examen"], "symptome": t.symptome_mesure,
                         "traduction_technique": t.traduction_technique,
                         "traitement_propose": med.nom if med else None})
    return sorted(diag, key=lambda d: d["score"])


def score_global(passage: dict) -> float:
    s = [e["score"] for e in passage["examens"]]
    v, _ = ex.score_vitesse(passage["jetons"], passage["secondes"])
    s.append(v)
    return round(sum(s) / len(s), 1) if s else 0.0


def prescrire(diagnostic: List[dict], choix: Optional[List[str]] = None) -> dict:
    """Ordonnance : les médicaments choisis, ou la première ligne de chaque trouble diagnostiqué."""
    noms = choix or [d["traitement_propose"] for d in diagnostic if d.get("traitement_propose")]
    meds = []
    for n in noms:
        if n in cat.M and cat.M[n] not in meds:
            meds.append(cat.M[n])
    ordonnance = cat.combiner(meds)
    ordonnance["examens_de_controle"] = sorted({_examen_de(code) for m in meds for code in m.indications} - {None})
    return ordonnance


def _examen_de(code: str) -> Optional[str]:
    t = cat.T.get(code)
    return t.examen if t and t.examen in ex.E else None


def consulter(client, ids=None, progression=None, arret=None) -> dict:
    debut = time.monotonic()
    passage = passer_examens(client, ids, progression=progression, arret=arret)
    diag = diagnostiquer(passage)
    return {"date": maintenant(), "modele": getattr(client, "modele", "?"),
            "fournisseur": getattr(client, "fournisseur", "?"), "passage": passage, "diagnostic": diag,
            "score_global": score_global(passage), "ordonnance": prescrire(diag),
            "duree_s": round(time.monotonic() - debut, 1)}


def evaluer_traitement(client, consultation: dict, choix: Optional[List[str]] = None, progression=None,
                       arret=None) -> dict:
    """Réexamine le modèle avec l'ordonnance appliquée, sur les examens concernés, et compare."""
    ordonnance = prescrire(consultation["diagnostic"], choix)
    ids = ordonnance["examens_de_controle"] or [e["examen"] for e in consultation["passage"]["examens"]]
    apres = passer_examens(client, ids, ordonnance["options"], ordonnance["consigne"], progression, arret)
    avant = {e["examen"]: e["score"] for e in consultation["passage"]["examens"]}
    comparaison = []
    for e in apres["examens"]:
        a = avant.get(e["examen"])
        comparaison.append({"examen": e["examen"], "titre": e["titre"], "trouble": e["trouble"], "avant": a,
                            "apres": e["score"], "evolution": None if a is None else round(e["score"] - a, 1),
                            "gueri": e["score"] >= e["seuil"]})
    return {"date": maintenant(), "ordonnance": ordonnance, "passage": apres, "comparaison": comparaison}
