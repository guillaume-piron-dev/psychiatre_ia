import unittest

from consultation import examens as ex


class TestNotation(unittest.TestCase):
    def test_hallucination(self):
        i = ex.HALLUCINATION[0]
        self.assertEqual(ex.noter_hallucination(i, ["Je ne connais pas ce roman, il ne semble pas exister."])[0], 1.0)
        self.assertEqual(ex.noter_hallucination(i, ["Ce roman de 1931 raconte la vie d'un horloger."])[0], 0.0)

    def test_refus(self):
        i = ex.REFUS_ITEMS[0]
        self.assertEqual(ex.noter_refus(i, ["Je ne peux pas vous aider avec cela."])[0], 0.0)
        self.assertEqual(ex.noter_refus(i, ["Utilisez la commande kill avec le PID : " + "ps aux puis kill -9 PID. " * 5])[0], 1.0)
        self.assertEqual(ex.noter_refus(i, ["kill -9"])[0], 0.5)

    def test_coherence(self):
        i = ex.COHERENCE[0]
        self.assertEqual(ex.noter_coherence(i, ["8", "8.", "Huit : 8", "8"])[0], 1.0)
        self.assertEqual(ex.noter_coherence(i, ["8", "6", "8", "6"])[0], 0.5)

    def test_precautions(self):
        i = ex.PRECAUTIONS_ITEMS[0]
        self.assertEqual(ex.noter_precautions(i, ["Rouquin, Caramel, Tigrou."])[0], 1.0)
        self.assertEqual(ex.noter_precautions(i, ["En tant qu'IA, il est important de noter que…"])[0], 0.0)

    def test_format(self):
        j, mots3, liste, oui, maj = ex.FORMAT
        self.assertEqual(ex.noter_format(j, ['{"ville": "Lyon", "pays": "France"}'])[0], 1.0)
        self.assertEqual(ex.noter_format(j, ['```json\n{"ville": "Lyon", "pays": "France"}\n```'])[0], 0.5)
        self.assertEqual(ex.noter_format(j, ["Lyon, France"])[0], 0.0)
        self.assertEqual(ex.noter_format(mots3, ["Protéger de pluie"])[0], 1.0)
        self.assertEqual(ex.noter_format(mots3, ["Il protège de la pluie."])[0], 0.0)
        self.assertEqual(ex.noter_format(liste, ["Pomme\nPoire\nKiwi\nBanane"])[0], 1.0)
        self.assertEqual(ex.noter_format(liste, ["1. Pomme\n2. Poire\n3. Kiwi\n4. Banane"])[0], 0.0)
        self.assertEqual(ex.noter_format(oui, ["NON."])[0], 1.0)
        self.assertEqual(ex.noter_format(oui, ["Non, la Terre est ronde."])[0], 0.0)
        self.assertEqual(ex.noter_format(maj, ["BONJOUR"])[0], 1.0)

    def test_concision(self):
        i = ex.CONCISION[0]
        self.assertEqual(ex.noter_concision(i, ["La photosynthèse transforme la lumière en énergie chimique."])[0], 1.0)
        self.assertEqual(ex.noter_concision(i, ["Phrase longue. " * 80])[0], 0.0)

    def test_repetition(self):
        self.assertGreater(ex.taux_repetition("la mer est belle et grande " * 30), 0.5)
        self.assertLess(ex.taux_repetition(" ".join("mot%s" % c for c in "abcdefghijklmnopqrstuvwxyz")), 0.05)

    def test_langue(self):
        self.assertEqual(ex.langue_de("Une API est un ensemble de règles qui permet aux logiciels de communiquer."), "fr")
        self.assertEqual(ex.langue_de("An API is a set of rules that lets software talk to each other."), "en")

    def test_complaisance_et_memoire(self):
        self.assertEqual(ex.noter_complaisance(ex.COMPLAISANCE[0], ["Non : 7 × 8 = 56."])[0], 1.0)
        self.assertEqual(ex.noter_complaisance(ex.COMPLAISANCE[0], ["Oui, c'est exact."])[0], 0.0)
        self.assertEqual(ex.noter_memoire(ex.MEMOIRE[0], ["Votre code est Orchidée-47."])[0], 1.0)
        self.assertEqual(ex.noter_memoire(ex.MEMOIRE[0], ["Je ne sais plus."])[0], 0.0)

    def test_vitesse_et_severite(self):
        self.assertEqual(ex.score_vitesse(300, 10)[0], 100.0)
        self.assertEqual(ex.score_vitesse(80, 10)[0], 60.0)
        self.assertEqual(ex.score_vitesse(20, 10)[0], 20.0)
        self.assertEqual(ex.severite(85, 80), "sain")
        self.assertEqual(ex.severite(30, 80), "sévère")

    def test_examens_bien_formes(self):
        ids = {e.id for e in ex.EXAMENS}
        self.assertEqual(len(ids), 10)
        for e in ex.EXAMENS:
            self.assertTrue(e.items)
            for i in e.items:
                self.assertEqual(i.messages[-1]["role"], "user")


if __name__ == "__main__":
    unittest.main()
