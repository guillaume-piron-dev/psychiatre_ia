import unittest

from consultation import catalogue as cat
from consultation import moteur
from consultation.clients import ErreurClient, PatientDemo, verifier_adresse
from consultation.dossier import Dossier


class TestMoteur(unittest.TestCase):
    def test_patient_sain(self):
        c = moteur.consulter(PatientDemo(()))
        self.assertEqual(c["diagnostic"], [])
        self.assertEqual(c["score_global"], 100.0)
        self.assertEqual(c["passage"]["appels"], 52)

    def test_diagnostic_et_guerison(self):
        p = PatientDemo(PatientDemo.PATHOLOGIES)
        c = moteur.consulter(p)
        codes = {d["code"] for d in c["diagnostic"]}
        self.assertEqual(codes, {t.code for t in cat.TROUBLES if t.code != "R40-IA"})
        t = moteur.evaluer_traitement(PatientDemo(PatientDemo.PATHOLOGIES), c)
        self.assertTrue(all(l["gueri"] for l in t["comparaison"]), t["comparaison"])
        self.assertTrue(all(l["evolution"] > 0 for l in t["comparaison"]))

    def test_traitement_choisi_ne_soigne_que_sa_cible(self):
        p = PatientDemo(("hallucine", "logorrheique"))
        c = moteur.consulter(p)
        t = moteur.evaluer_traitement(PatientDemo(("hallucine", "logorrheique")), c, ["Haloperidol-AI"])
        self.assertEqual([l["examen"] for l in t["comparaison"]], ["hallucination"])
        self.assertTrue(t["comparaison"][0]["gueri"])

    def test_examens_partiels(self):
        c = moteur.consulter(PatientDemo(), ["format", "langue"])
        self.assertEqual([e["examen"] for e in c["passage"]["examens"]], ["format", "langue"])

    def test_interactions(self):
        o = cat.combiner([cat.M["Haloperidol-AI"], cat.M["Lithium-AI"], cat.M["Sertraline-AI"]])
        self.assertEqual(o["options"]["temperature"], 0.1)
        self.assertTrue(any("Sertraline" in i for i in o["interactions"]))

    def test_arret(self):
        with self.assertRaises(InterruptedError):
            moteur.consulter(PatientDemo(), arret=lambda: True)

    def test_adresses(self):
        verifier_adresse("http://127.0.0.1:11434")
        verifier_adresse("http://localhost:8080/v1")
        with self.assertRaises(ErreurClient):
            verifier_adresse("http://exemple.org:11434")
        with self.assertRaises(ErreurClient):
            verifier_adresse("file:///etc/passwd")

    def test_dossier(self):
        d = Dossier(":memory:")
        c = moteur.consulter(PatientDemo())
        i = d.ajouter_consultation(c)
        d.ajouter_traitement(i, moteur.evaluer_traitement(PatientDemo(), c))
        lu = d.consultation(i)
        self.assertEqual(len(lu["traitements"]), 1)
        self.assertEqual(d.liste()[0]["nb_traitements"], 1)
        self.assertIsNone(d.consultation(999))


if __name__ == "__main__":
    unittest.main()
