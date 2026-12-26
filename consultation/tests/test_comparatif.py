import json
import tempfile
import unittest
from pathlib import Path

from consultation import moteur
from consultation.cli import main as cli_main
from consultation.clients import PatientDemo
from consultation.comparatif import comparer
from consultation.dossier import Dossier


def fausse(cid, modele, scores, fournisseur="ollama", global_=None, traitements=()):
    return {"id": cid, "date": "2026-12-20T20:00:%02d" % cid, "modele": modele, "fournisseur": fournisseur,
            "score_global": global_ if global_ is not None else round(sum(scores.values()) / len(scores), 1), "duree_s": 10,
            "passage": {"jetons": 1000, "secondes": 50, "appels": 3,
                        "examens": [{"examen": k, "titre": k.title(), "trouble": "X-" + k, "seuil": 80, "score": v} for k, v in scores.items()]},
            "diagnostic": [{"code": "X-" + k} for k, v in scores.items() if v < 80], "traitements": list(traitements)}


class TestComparer(unittest.TestCase):
    def test_garde_la_derniere_par_modele_et_classe(self):
        cs = [fausse(1, "a", {"format": 40, "langue": 90}), fausse(2, "b", {"format": 100, "langue": 70}),
              fausse(3, "a", {"format": 90, "langue": 95}), fausse(4, "demo", {"format": 10}, fournisseur="demo")]
        r = comparer(cs)
        self.assertEqual([m["modele"] for m in r["modeles"]], ["a", "b"])
        self.assertEqual(r["modeles"][0]["consultation_id"], 3)
        self.assertEqual(r["modeles"][0]["debit"], 20.0)
        ligne = {l["examen"]: l for l in r["examens"]}
        self.assertEqual(ligne["format"]["meilleurs"], ["b"])
        self.assertEqual(ligne["langue"]["scores"], {"a": 95, "b": 70})
        egal = comparer([fausse(1, "a", {"format": 100}), fausse(2, "b", {"format": 100})])
        self.assertEqual(egal["examens"][0]["meilleurs"], [])

    def test_demo_sur_demande_et_examens_manquants(self):
        cs = [fausse(1, "a", {"format": 50}), fausse(2, "x", {"langue": 30}, fournisseur="demo")]
        r = comparer(cs, inclure_demo=True)
        self.assertEqual({m["modele"] for m in r["modeles"]}, {"a", "patient de démonstration"})
        ligne = {l["examen"]: l for l in r["examens"]}
        self.assertIsNone(ligne["langue"]["scores"]["a"])
        self.assertEqual(ligne["langue"]["meilleurs"], [])  # une seule valeur : pas de « meilleur »

    def test_resume_du_traitement(self):
        t = {"ordonnance": {"medicaments": ["Haloperidol-AI"]},
             "comparaison": [{"evolution": 30, "gueri": True}, {"evolution": -10, "gueri": False}]}
        r = comparer([fausse(1, "a", {"format": 50}, traitements=[t]), fausse(2, "b", {"format": 60})])
        tr = {m["modele"]: m["traitement"] for m in r["modeles"]}
        self.assertEqual(tr["a"], {"medicaments": ["Haloperidol-AI"], "vises": 2, "gueris": 1, "gain_moyen": 10.0})
        self.assertIsNone(tr["b"])


class TestExport(unittest.TestCase):
    def test_jsonl_et_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = str(Path(tmp) / "d.sqlite3")
            d = Dossier(base)
            client = PatientDemo(("hallucine",))
            c = moteur.consulter(client, ["hallucination", "format"])
            cid = d.ajouter_consultation(c)
            d.ajouter_traitement(cid, moteur.evaluer_traitement(client, c, None))
            d.ajouter_consultation(moteur.consulter(PatientDemo(()), ["format"]))
            lignes = d.exporter_jsonl().splitlines()
            d.fermer()
            self.assertEqual(len(lignes), 2)
            premiere = json.loads(lignes[0])
            self.assertEqual(premiere["id"], cid)
            self.assertEqual(len(premiere["traitements"]), 1)
            sortie = Path(tmp) / "export.jsonl"
            self.assertEqual(cli_main(["--base", base, "--exporter", str(sortie)]), 0)
            self.assertEqual(sortie.read_text(encoding="utf-8").splitlines(), lignes)


if __name__ == "__main__":
    unittest.main()
