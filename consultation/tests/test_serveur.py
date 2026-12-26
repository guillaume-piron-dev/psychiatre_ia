import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from consultation.serveur import creer_serveur


class TestServeur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.srv = creer_serveur(0, str(Path(cls.tmp.name) / "d.sqlite3"), "http://127.0.0.1:9")
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.srv.RequestHandlerClass.etat.dossier.fermer()
        cls.tmp.cleanup()

    def req(self, methode, chemin, corps=None, entetes=None):
        cx = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": "127.0.0.1:%d" % self.port}
        h.update(entetes or {})
        cx.request(methode, chemin, json.dumps(corps) if corps is not None else None, h)
        r = cx.getresponse()
        data = r.read()
        cx.close()
        return r, data

    def test_interface_et_csp(self):
        r, data = self.req("GET", "/")
        self.assertEqual(r.status, 200)
        self.assertIn("default-src 'self'", r.getheader("Content-Security-Policy"))
        self.assertIn(b"Psychiatre IA", data)
        r, _ = self.req("GET", "/ui/app.js")
        self.assertEqual(r.getheader("Content-Type"), "text/javascript; charset=utf-8")
        r, _ = self.req("GET", "/ui/../serveur.py")
        self.assertEqual(r.status, 404)

    def test_hote_refuse(self):
        r, _ = self.req("GET", "/api/consultations", entetes={"Host": "attaquant.example:80"})
        self.assertEqual(r.status, 403)

    def test_post_sans_entete(self):
        r, _ = self.req("POST", "/api/consultations", {"fournisseur": "demo"})
        self.assertEqual(r.status, 403)

    def test_etat_ollama_absent(self):
        r, data = self.req("GET", "/api/etat")
        self.assertEqual(r.status, 200)
        self.assertFalse(json.loads(data)["ollama"]["joignable"])

    def test_parcours_complet(self):
        h = {"X-Psychiatre": "1", "Content-Type": "application/json"}
        r, data = self.req("POST", "/api/consultations", {"fournisseur": "demo", "pathologies": ["hallucine", "dissocie"]}, h)
        self.assertEqual(r.status, 202)
        tache = json.loads(data)["tache"]
        for _ in range(100):
            t = json.loads(self.req("GET", "/api/taches/%d" % tache)[1])
            if t["etat"] != "en cours":
                break
            time.sleep(0.05)
        self.assertEqual(t["etat"], "terminée", t)
        cid = t["resultat"]["consultation_id"]
        c = json.loads(self.req("GET", "/api/consultations/%d" % cid)[1])
        self.assertEqual({d["code"] for d in c["diagnostic"]}, {"F20-IA", "F44-IA"})
        r, data = self.req("POST", "/api/consultations/%d/traitement" % cid, {"medicaments": ["Haloperidol-AI", "Olanzapine-AI"]}, h)
        tache = json.loads(data)["tache"]
        for _ in range(100):
            t = json.loads(self.req("GET", "/api/taches/%d" % tache)[1])
            if t["etat"] != "en cours":
                break
            time.sleep(0.05)
        self.assertEqual(t["etat"], "terminée", t)
        c = json.loads(self.req("GET", "/api/consultations/%d" % cid)[1])
        self.assertTrue(all(l["gueri"] for l in c["traitements"][0]["comparaison"]))
        r, data = self.req("GET", "/api/consultations/%d/rapport" % cid)
        self.assertEqual(r.status, 200)
        self.assertNotIn(b"<script", data)
        r, data = self.req("GET", "/api/export.jsonl")
        self.assertEqual(r.status, 200)
        self.assertIn("attachment", r.getheader("Content-Disposition"))
        self.assertIn(cid, [json.loads(l)["id"] for l in data.decode("utf-8").splitlines()])
        r, _ = self.req("GET", "/api/export.jsonl", entetes={"Host": "attaquant.example:80"})
        self.assertEqual(r.status, 403)
        comp = json.loads(self.req("GET", "/api/comparatif")[1])
        self.assertEqual(comp["modeles"], [])  # le patient de démonstration est exclu par défaut
        comp = json.loads(self.req("GET", "/api/comparatif?demo=1")[1])
        self.assertEqual(comp["modeles"][0]["modele"], "patient de démonstration")
        self.assertEqual(comp["modeles"][0]["traitement"]["gueris"], 2)

    def test_ollama_injoignable_donne_une_erreur_lisible(self):
        h = {"X-Psychiatre": "1", "Content-Type": "application/json"}
        r, data = self.req("POST", "/api/consultations", {"fournisseur": "ollama", "modele": "x", "examens": ["format"]}, h)
        tache = json.loads(data)["tache"]
        for _ in range(100):
            t = json.loads(self.req("GET", "/api/taches/%d" % tache)[1])
            if t["etat"] != "en cours":
                break
            time.sleep(0.05)
        self.assertEqual(t["etat"], "erreur")
        self.assertIn("injoignable", t["erreur"])

    def test_echappement_dans_le_rapport(self):
        from consultation import moteur
        from consultation.clients import PatientDemo, Reponse
        from consultation.rapport import rapport_html

        class Malveillant(PatientDemo):
            def chat(self, messages, options=None, consigne=""):
                return Reponse('<img src=x onerror="alert(1)"><script>alert(2)</script>', 10, 1)

        c = moteur.consulter(Malveillant(()), ["format"])
        html = rapport_html(c)
        self.assertNotIn("<script>alert", html)
        self.assertNotIn('<img src=x', html)


if __name__ == "__main__":
    unittest.main()
