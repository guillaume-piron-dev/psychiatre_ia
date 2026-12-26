"""Ce qui change quand l'application est installée : emplacement des données, arrêt, double lancement."""
import http.client
import os
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from consultation import chemins, serveur


class TestChemins(unittest.TestCase):
    def test_sources(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("PSYCHIATRE_DONNEES", None)
            self.assertEqual(chemins.dossier_donnees().name, "donnees")

    def test_variable_prioritaire(self):
        with mock.patch.dict(os.environ, {"PSYCHIATRE_DONNEES": "ailleurs"}), \
                mock.patch.object(sys, "frozen", True, create=True):
            self.assertEqual(chemins.dossier_donnees(), Path("ailleurs"))

    def test_installee_hors_du_programme(self):
        programme = Path(chemins.__file__).resolve().parent.parent
        for plateforme, attendu in (("win32", "PsychiatreIA"), ("darwin", "PsychiatreIA"), ("linux", "psychiatre_ia")):
            with mock.patch.dict(os.environ, {"LOCALAPPDATA": "local", "XDG_DATA_HOME": "xdg"}), \
                    mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(sys, "platform", plateforme):
                os.environ.pop("PSYCHIATRE_DONNEES", None)
                d = chemins.dossier_donnees()
            self.assertEqual(d.name, attendu)
            self.assertNotIn(programme, d.parents)


class TestArretEtDoubleLancement(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.srv = serveur.creer_serveur(0, str(Path(self.tmp.name) / "d.sqlite3"), "http://127.0.0.1:9")
        self.port = self.srv.server_address[1]
        self.fil = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.fil.start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.srv.RequestHandlerClass.etat.dossier.fermer()
        self.tmp.cleanup()

    def _quitter(self, entetes):
        cx = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        cx.request("POST", "/api/quitter", "{}", entetes)
        statut = cx.getresponse().status
        cx.close()
        return statut

    def test_un_autre_site_ne_peut_pas_arreter(self):
        self.assertEqual(self._quitter({}), 403)
        self.assertTrue(self.fil.is_alive())

    def test_quitter(self):
        self.assertEqual(self._quitter({"X-Psychiatre": "1"}), 200)
        self.fil.join(5)
        self.assertFalse(self.fil.is_alive())

    def test_deja_lancee(self):
        self.assertTrue(serveur.deja_lancee(self.port))
        with mock.patch("webbrowser.open") as ouvrir:
            serveur.main(["--port", str(self.port)])  # rend la main au lieu d'ouvrir un second serveur
        ouvrir.assert_called_once()

    def test_autre_programme_sur_le_port(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.assertFalse(serveur.deja_lancee(s.getsockname()[1]))


if __name__ == "__main__":
    unittest.main()
