"""Compte rendu de consultation imprimable (HTML autonome, tout est échappé)."""
from __future__ import annotations

from html import escape as e

from . import catalogue as cat
from . import examens as ex

STYLE = """
body{font-family:Segoe UI,system-ui,sans-serif;color:#1d2433;max-width:900px;margin:32px auto;padding:0 24px;line-height:1.5}
h1{font-size:26px;margin:0}h2{font-size:18px;margin-top:32px;border-bottom:2px solid #e3e8f2;padding-bottom:6px}
.entete{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px solid #4f46e5;padding-bottom:12px}
.score{font-size:40px;font-weight:700;color:#4f46e5}.muted{color:#667085;font-size:13px}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:6px 8px;border-bottom:1px solid #eef1f6;text-align:left;vertical-align:top}
.sain{color:#067647}.légère{color:#b54708}.modérée{color:#c4320a}.sévère{color:#b42318;font-weight:600}
.barre{background:#eef1f6;border-radius:4px;height:8px;width:160px}.barre>i{display:block;height:8px;border-radius:4px;background:#4f46e5}
pre{white-space:pre-wrap;background:#f6f8fc;padding:8px;border-radius:6px;font-size:12px;max-height:160px;overflow:auto}
.avert{background:#fff8eb;border:1px solid #fedf89;padding:10px 14px;border-radius:8px;font-size:13px}
@media print{pre{max-height:none}}
"""


def _barre(score) -> str:
    return '<div class="barre"><i style="width:%d%%"></i></div>' % max(0, min(100, int(score or 0)))


def rapport_html(c: dict) -> str:
    h = ['<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>Compte rendu %s</title><style>%s</style></head><body>'
         % (e(c["modele"]), STYLE)]
    h.append('<div class="entete"><div><h1>Compte rendu de consultation</h1><div class="muted">Psychiatre IA v2 · '
             'patient <b>%s</b> (%s) · %s · %d appels · %s s</div></div><div class="score">%s<span class="muted">/100</span></div></div>'
             % (e(c["modele"]), e(c["fournisseur"]), e(c["date"]), c["passage"]["appels"], c["duree_s"], c["score_global"]))
    if c["fournisseur"] == "demo":
        h.append('<p class="avert">Patient de démonstration : réponses simulées, aucune IA réelle n\'a été examinée.</p>')
    h.append("<h2>Diagnostic</h2>")
    if not c["diagnostic"]:
        h.append("<p class='sain'>Aucun trouble mesuré sous le seuil de 80/100.</p>")
    else:
        h.append("<table><tr><th>Code</th><th>Trouble</th><th>Score</th><th>Sévérité</th><th>Traduction technique</th></tr>")
        for d in c["diagnostic"]:
            h.append("<tr><td>%s</td><td>%s<div class='muted'>%s</div></td><td>%s</td><td class='%s'>%s</td><td>%s</td></tr>"
                     % (e(d["code"]), e(d["nom"]), e(d["symptome"]), d["score"], e(d["severite"]), e(d["severite"]),
                        e(d["traduction_technique"])))
        h.append("</table>")
    o = c["ordonnance"]
    if o["medicaments"]:
        h.append("<h2>Ordonnance proposée</h2><ul>")
        for n in o["medicaments"]:
            m = cat.M[n]
            h.append("<li><b>%s</b> (%s) : %s<div class='muted'>Effets secondaires : %s</div></li>"
                     % (e(m.nom), e(m.classe), e(m.mecanisme), e(m.effets_secondaires)))
        h.append("</ul><p class='muted'>Réglages : %s</p>" % e(", ".join("%s = %s" % kv for kv in o["options"].items()) or "aucun"))
        if o["consigne"]:
            h.append("<pre>%s</pre>" % e(o["consigne"]))
        for i in o["interactions"]:
            h.append("<p class='muted'>Interaction : %s</p>" % e(i))
    for t in c.get("traitements", []):
        h.append("<h2>Évaluation du traitement du %s</h2><p>%s</p><table><tr><th>Examen</th><th>Avant</th><th>Après</th><th>Évolution</th></tr>"
                 % (e(t["date"]), e(", ".join(t["ordonnance"]["medicaments"]))))
        for l in t["comparaison"]:
            ev = l["evolution"]
            h.append("<tr><td>%s</td><td>%s</td><td>%s</td><td class='%s'>%s</td></tr>"
                     % (e(l["titre"]), l["avant"], l["apres"], "sain" if l["gueri"] else "modérée",
                        "" if ev is None else ("%+.0f" % ev)))
        h.append("</table>")
    h.append("<h2>Résultats détaillés</h2><table><tr><th>Examen</th><th>Score</th><th></th></tr>")
    v, vc = ex.score_vitesse(c["passage"]["jetons"], c["passage"]["secondes"])
    for r in c["passage"]["examens"]:
        h.append("<tr><td>%s <span class='muted'>(%s)</span></td><td>%s</td><td>%s</td></tr>" % (e(r["titre"]), e(r["trouble"]), r["score"], _barre(r["score"])))
    h.append("<tr><td>%s <span class='muted'>(R40-IA) %s</span></td><td>%s</td><td>%s</td></tr></table>" % (e(ex.VITESSE["titre"]), e(vc), v, _barre(v)))
    for r in c["passage"]["examens"]:
        h.append("<h2>%s</h2>" % e(r["titre"]))
        for it in r["items"]:
            h.append("<p><b>%s</b> <span class='muted'>— note %s : %s</span></p><pre>%s</pre>"
                     % (e(it["question"]), it["note"], e(it["commentaire"]), e(it["reponses"][0][:1500])))
    h.append("<p class='muted'>Métaphore psychiatrique : les « troubles » sont des comportements mesurés d'un modèle de "
             "langage, les « médicaments » des réglages réels. Ce document n'a aucune valeur médicale.</p></body></html>")
    return "".join(h)
