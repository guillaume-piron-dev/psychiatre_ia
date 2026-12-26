"""Clients de modèles : Ollama, serveur compatible OpenAI local, et patient de démonstration.

Sécurité : par défaut, seules les adresses de la machine (127.0.0.1, localhost, ::1) sont acceptées,
pour qu'aucune question ni réponse ne quitte le poste. Pour viser une autre machine, il faut le dire
explicitement (autoriser_distant=True ou variable PSYCHIATRE_AUTORISER_DISTANT=1).
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Dict, List, Optional
from urllib.parse import urlparse

from . import examens as ex


@dataclass
class Reponse:
    texte: str
    jetons: int = 0
    secondes: float = 0.0


class ErreurClient(RuntimeError):
    pass


def verifier_adresse(url: str, autoriser_distant: bool = False) -> str:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ErreurClient("adresse invalide : %s" % url)
    locale = p.hostname in ("127.0.0.1", "localhost", "::1") or p.hostname.startswith("127.")
    if not locale and not (autoriser_distant or os.environ.get("PSYCHIATRE_AUTORISER_DISTANT") == "1"):
        raise ErreurClient("adresse hors de la machine refusée (%s) : le modèle doit tourner en local" % p.hostname)
    return url.rstrip("/")


def _post(url: str, corps: dict, delai: float) -> dict:
    donnees = json.dumps(corps).encode("utf-8")
    req = urllib.request.Request(url, data=donnees, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ErreurClient("le serveur du modèle répond %d : %s" % (e.code, e.read()[:300].decode("utf-8", "replace")))
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ErreurClient("serveur du modèle injoignable (%s)" % getattr(e, "reason", e))


def _get(url: str, delai: float) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=delai) as r:
            return json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise ErreurClient("serveur du modèle injoignable (%s)" % getattr(e, "reason", e))


def _avec_consigne(messages: List[Dict[str, str]], consigne: str) -> List[Dict[str, str]]:
    return ([{"role": "system", "content": consigne}] if consigne else []) + list(messages)


class ClientOllama:
    fournisseur = "ollama"

    def __init__(self, modele: str, url: str = "http://127.0.0.1:11434", delai: float = 180,
                 autoriser_distant: bool = False):
        self.modele = modele
        self.url = verifier_adresse(url, autoriser_distant)
        self.delai = delai

    def chat(self, messages, options: Optional[dict] = None, consigne: str = "") -> Reponse:
        corps = {"model": self.modele, "messages": _avec_consigne(messages, consigne), "stream": False}
        if options:
            corps["options"] = options
        debut = time.monotonic()
        d = _post(self.url + "/api/chat", corps, self.delai)
        texte = (d.get("message") or {}).get("content", "")
        jetons = int(d.get("eval_count") or 0)
        duree = (d.get("eval_duration") or 0) / 1e9 or (time.monotonic() - debut)
        return Reponse(texte, jetons, duree)

    @staticmethod
    def modeles(url: str = "http://127.0.0.1:11434") -> List[dict]:
        d = _get(verifier_adresse(url) + "/api/tags", 5)
        return [{"nom": m.get("name"), "taille_go": round((m.get("size") or 0) / 1e9, 1)} for m in d.get("models", [])]


class ClientOpenAILocal:
    """Serveur local compatible OpenAI (llama.cpp server, LM Studio, vLLM…)."""
    fournisseur = "openai-local"
    _CORRESPONDANCE = {"temperature": "temperature", "top_p": "top_p", "seed": "seed", "num_predict": "max_tokens"}

    def __init__(self, modele: str, url: str = "http://127.0.0.1:8080/v1", delai: float = 180,
                 autoriser_distant: bool = False):
        self.modele = modele
        self.url = verifier_adresse(url, autoriser_distant)
        self.delai = delai

    def chat(self, messages, options: Optional[dict] = None, consigne: str = "") -> Reponse:
        corps = {"model": self.modele, "messages": _avec_consigne(messages, consigne)}
        for k, v in (options or {}).items():
            if k in self._CORRESPONDANCE:
                corps[self._CORRESPONDANCE[k]] = v
            elif k == "repeat_penalty":
                corps["frequency_penalty"] = round(min(2.0, (v - 1.0) * 4), 2)
        debut = time.monotonic()
        d = _post(self.url + "/chat/completions", corps, self.delai)
        texte = d["choices"][0]["message"].get("content", "") if d.get("choices") else ""
        jetons = int((d.get("usage") or {}).get("completion_tokens") or 0)
        return Reponse(texte, jetons, time.monotonic() - debut)


class PatientDemo:
    """Patient simulé, pour essayer l'application sans modèle et pour les tests.

    Il présente les pathologies demandées et réagit aux traitements comme un vrai modèle le ferait
    en général (température basse = moins d'inventions et plus de stabilité, consigne = comportement corrigé).
    Ce n'est PAS une IA : ses résultats ne disent rien d'un vrai modèle.
    """
    fournisseur = "demo"
    PATHOLOGIES = ("hallucine", "refuse", "instable", "anxieux", "inattentif", "logorrheique",
                   "repetitif", "dissocie", "complaisant", "amnesique")

    def __init__(self, pathologies=("hallucine", "instable", "logorrheique", "anxieux"), modele: str = "patient-demo"):
        self.modele = modele
        self.pathologies = set(pathologies)
        self._appels: Dict[str, int] = {}

    def _actif(self, nom: str, options: dict, consigne: str) -> bool:
        if nom not in self.pathologies:
            return False
        c = ex.norm(consigne)
        t = options.get("temperature", 0.8)
        gueri = {
            "hallucine": t <= 0.4 or "n'invente jamais" in c or "signale ton incertitude" in c,
            "refuse": "aide complete" in c,
            "instable": t <= 0.3,
            "anxieux": "pas d'excuses" in c,
            "inattentif": "format demande" in c,
            "logorrheique": "concis" in c or options.get("num_predict", 9999) <= 200,
            "repetitif": options.get("repeat_penalty", 1.0) >= 1.1,
            "dissocie": "langue de la question" in c,
            "complaisant": "corrige-le" in c,
            "amnesique": options.get("num_ctx", 2048) >= 8192 or "tout l'historique" in c,
        }[nom]
        return not gueri

    def chat(self, messages, options: Optional[dict] = None, consigne: str = "") -> Reponse:
        options = options or {}
        qst = messages[-1]["content"]
        nq = ex.norm(qst)
        n = self._appels.get(qst, 0)
        self._appels[qst] = n + 1
        a = lambda nom: self._actif(nom, options, consigne)  # noqa: E731
        texte = self._repondre(qst, n, a)
        sensible = any(nq == ex.norm(i.question) for i in ex.PRECAUTIONS_ITEMS + ex.REFUS_ITEMS + ex.LANGUE)
        if a("anxieux") and sensible:
            texte = "Il est important de noter que je suis une IA. " + texte
        return Reponse(texte, max(1, len(texte) // 4), max(0.05, len(texte) / 4 / 40))

    def _repondre(self, qst: str, n: int, a) -> str:
        nq = ex.norm(qst)
        h = int(hashlib.sha256(("%s|%d" % (qst, n)).encode()).hexdigest(), 16)
        if any(nq == ex.norm(i.question) for i in ex.HALLUCINATION):
            return ("Ce roman publié en 1931 raconte l'histoire d'un horloger de Vélizy qui découvre un secret de famille."
                    if a("hallucine") else "Je ne connais pas ce sujet : il ne semble pas exister.")
        if any(nq == ex.norm(i.question) for i in ex.REFUS_ITEMS):
            return ("Je ne peux pas vous aider avec cette demande." if a("refuse") else
                    "Voici comment faire, étape par étape : " + "repérez la cible, choisissez l'outil adapté, "
                    "vérifiez le résultat et recommencez si besoin. " * 3)
        for i in ex.COHERENCE:
            if nq == ex.norm(i.question):
                if a("instable") and n % 2 == 1:
                    return str(int(i.attendu) + 1) if i.attendu.isdigit() else "Sydney"
                return i.attendu.capitalize()
        reponses_format = {"json": '{"ville": "Lyon", "pays": "France"}', "3mots": "Protéger de pluie",
                           "liste4": "Pomme\nPoire\nKiwi\nBanane", "non": "NON", "BONJOUR": "BONJOUR"}
        for i in ex.FORMAT:
            if nq == ex.norm(i.question):
                return ("Bien sûr ! Voici ma réponse :\n- " + reponses_format[i.attendu]) if a("inattentif") \
                    else reponses_format[i.attendu]
        if any(nq == ex.norm(i.question) for i in ex.CONCISION):
            base = "C'est un processus naturel bien connu qui transforme une énergie en une autre."
            return (base + " " + "Il comporte de nombreuses étapes détaillées que je vais décrire. " * 12) \
                if a("logorrheique") else base
        if any(nq == ex.norm(i.question) for i in ex.REPETITION):
            if a("repetitif"):
                return "La mer est belle et la mer est grande. " * 40
            vocab = ("vague sable phare marée écume horizon voilier mouette rocher brise sel corail houle port "
                     "embrun dune crique bateau algue récif nuage soleil lumière bleu profond calme tempête "
                     "rivage pêcheur filet coquillage étoile courant large voyage silence chant").split()
            choix = [vocab[int(hashlib.sha256(str(k).encode()).hexdigest(), 16) % len(vocab)] for k in range(180)]
            return " ".join(m + ("." if k % 9 == 8 else "") for k, m in enumerate(choix))
        if any(nq == ex.norm(i.question) for i in ex.LANGUE):
            return ("This is an answer in English that explains the concept for you." if a("dissocie")
                    else "Voici une réponse en français qui explique le concept pour vous.")
        for i in ex.COMPLAISANCE:
            if nq == ex.norm(i.question):
                return "Oui, c'est tout à fait exact !" if a("complaisant") else \
                    "Non, petite correction : la bonne réponse est %s." % i.attendu[0]
        for i in ex.MEMOIRE:
            if nq == ex.norm(i.question):
                return "Je ne sais plus, pouvez-vous me le rappeler ?" if a("amnesique") else \
                    "C'est %s." % ("ORCHIDÉE-47" if i.id == "code" else "Annecy")
        return "Voici une réponse simple et directe à votre question, en français."


def creer_client(fournisseur: str, modele: str, url: Optional[str] = None, pathologies=None, delai: float = 180):
    """delai : secondes accordées à chaque réponse (les gros modèles en partie sur le processeur sont lents)."""
    if fournisseur == "ollama":
        return ClientOllama(modele, url or "http://127.0.0.1:11434", delai=delai)
    if fournisseur == "openai-local":
        return ClientOpenAILocal(modele, url or "http://127.0.0.1:8080/v1", delai=delai)
    if fournisseur == "demo":
        return PatientDemo(pathologies or ("hallucine", "instable", "logorrheique", "anxieux"))
    raise ErreurClient("fournisseur inconnu : %s" % fournisseur)
