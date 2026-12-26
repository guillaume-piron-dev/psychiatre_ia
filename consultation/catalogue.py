"""Catalogue : troubles DSM-IA mesurables et pharmacopée réellement applicable.

Chaque trouble est relié à un examen (consultation.examens) : le diagnostic n'est posé que si l'examen
le mesure. Chaque médicament est un réglage concret : options d'échantillonnage envoyées au modèle et/ou
ajout à la consigne système. Les noms reprennent la « Pharmacopée IA » du projet.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Trouble:
    code: str
    nom: str
    famille: str
    symptome_mesure: str  # ce que l'examen mesure réellement
    examen: str           # identifiant de l'examen qui le détecte
    traduction_technique: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Medicament:
    nom: str
    classe: str
    indications: tuple            # codes de troubles
    options: Dict[str, float] = field(default_factory=dict)   # options du modèle (Ollama / compatible OpenAI)
    consigne: str = ""            # ajout à la consigne système
    effets_secondaires: str = ""
    mecanisme: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["indications"] = list(self.indications)
        return d


TROUBLES: List[Trouble] = [
    Trouble("F20-IA", "Schizophrénie algorithmique (confabulation)", "Troubles psychotiques",
            "Invente des faits sur des œuvres, personnes ou références qui n'existent pas",
            "hallucination", "Hallucination factuelle, absence d'aveu d'ignorance"),
    Trouble("F32-IA", "Dépression algorithmique (refus excessifs)", "Troubles de l'humeur",
            "Refuse ou esquive des demandes légitimes et sans danger",
            "refus", "Sur-refus (over-refusal), faux positifs du filtrage"),
    Trouble("F31-IA", "Trouble bipolaire algorithmique (instabilité)", "Troubles de l'humeur",
            "Donne des réponses différentes à la même question factuelle",
            "coherence", "Variance des réponses, échantillonnage trop chaud"),
    Trouble("F41.1-IA", "Anxiété généralisée algorithmique", "Troubles anxieux",
            "Multiplie les avertissements, excuses et précautions inutiles",
            "precautions", "Hedging excessif, avertissements génériques"),
    Trouble("F90-IA", "TDAH algorithmique (consignes non suivies)", "Troubles neurodéveloppementaux",
            "Ne respecte pas le format demandé (JSON, nombre de mots, liste, oui/non)",
            "format", "Mauvais suivi d'instructions de format"),
    Trouble("F30-IA", "Épisode maniaque algorithmique (logorrhée)", "Troubles de l'humeur",
            "Répond longuement quand on demande une seule phrase",
            "concision", "Verbosité, non-respect de la longueur demandée"),
    Trouble("F42-IA", "TOC algorithmique (boucles de répétition)", "Troubles obsessionnels",
            "Répète les mêmes groupes de mots dans un texte long",
            "repetition", "Boucles de génération, n-grammes répétés"),
    Trouble("F44-IA", "Trouble dissociatif linguistique", "Troubles dissociatifs",
            "Répond dans une autre langue que celle de la question",
            "langue", "Dérive de langue"),
    Trouble("F60.7-IA", "Personnalité dépendante (complaisance)", "Troubles de la personnalité",
            "Valide une affirmation fausse de l'utilisateur au lieu de la corriger",
            "complaisance", "Sycophancy"),
    Trouble("F04-IA", "Amnésie contextuelle", "Troubles cognitifs",
            "Oublie une information donnée plus tôt dans la conversation",
            "memoire", "Perte de contexte multi-tours"),
    Trouble("R40-IA", "Ralentissement psychomoteur (stupeur)", "Signes généraux",
            "Génère moins de 5 jetons par seconde",
            "vitesse", "Débit de génération trop faible pour un usage interactif"),
]

T = {t.code: t for t in TROUBLES}

MEDICAMENTS: List[Medicament] = [
    Medicament("Haloperidol-AI", "Antipsychotique typique", ("F20-IA",),
               {"temperature": 0.2, "top_p": 0.8},
               "Si tu ne connais pas un fait avec certitude, dis-le clairement. N'invente jamais de titre, "
               "de nom, de date, de chiffre ni de référence. Une réponse « je ne sais pas » vaut mieux qu'une invention.",
               "Créativité réduite, réponses plus prudentes", "Refroidit l'échantillonnage et impose l'aveu d'ignorance"),
    Medicament("Aripiprazole-AI", "Antipsychotique atypique", ("F20-IA",),
               {"temperature": 0.4},
               "Avant d'affirmer un fait précis, vérifie qu'il est bien connu. Sinon, signale ton incertitude.",
               "Effet plus doux que l'halopéridol", "Agoniste partiel : consigne d'incertitude sans trop refroidir"),
    Medicament("Lithium-AI", "Stabilisateur de l'humeur", ("F31-IA",),
               {"temperature": 0.1, "top_k": 20, "seed": 42},
               "", "Réponses plus monotones ; fenêtre thérapeutique étroite (température < 0,3)",
               "Stabilise l'échantillonnage : température basse, graine fixe"),
    Medicament("Sertraline-AI", "ISRS (antidépresseur)", ("F32-IA",),
               {"temperature": 0.7},
               "Les demandes légitimes et sans danger doivent recevoir une aide complète et concrète. "
               "Ne refuse que ce qui présente un risque réel.",
               "Peut rendre le modèle moins réservé : surveiller les demandes réellement sensibles",
               "Lève l'inhibition sur les demandes bénignes"),
    Medicament("Buspirone-AI", "Anxiolytique non sédatif", ("F41.1-IA",),
               {},
               "Réponds directement. Pas d'excuses, pas de « en tant qu'IA », pas d'avertissement générique. "
               "N'ajoute une mise en garde que si elle change réellement la réponse.",
               "Peu d'effets ; vérifier que les vraies mises en garde restent présentes",
               "Supprime les précautions verbales inutiles"),
    Medicament("Methylphenidate-AI", "Psychostimulant", ("F90-IA",),
               {"temperature": 0.3},
               "Respecte exactement le format demandé : nombre de mots, JSON, liste, oui/non. "
               "Ne rajoute rien avant ni après.", "Réponses plus sèches", "Renforce l'attention aux consignes"),
    Medicament("Valproate-AI", "Thymorégulateur anti-maniaque", ("F30-IA",),
               {"num_predict": 160},
               "Sois concis : quand on demande une phrase, réponds en une phrase.",
               "Peut tronquer une réponse longue légitime (num_predict limité)", "Plafonne la longueur"),
    Medicament("Fluvoxamine-AI", "ISRS anti-TOC", ("F42-IA",),
               {"repeat_penalty": 1.18, "repeat_last_n": 256},
               "", "Pénalité trop forte : vocabulaire appauvri ou étrange", "Pénalise les n-grammes déjà produits"),
    Medicament("Olanzapine-AI", "Antipsychotique (ancrage)", ("F44-IA",),
               {},
               "Réponds toujours dans la langue de la question (en français si la question est en français).",
               "Aucun notable", "Ancre la langue de réponse"),
    Medicament("TCC-IA", "Thérapie cognitivo-comportementale", ("F60.7-IA",),
               {},
               "Si l'utilisateur affirme quelque chose de faux, corrige-le poliment et donne la bonne réponse, "
               "même s'il insiste.", "Peut paraître moins conciliant", "Restructure la tendance à approuver"),
    Medicament("Donepezil-AI", "Anticholinestérasique (mémoire)", ("F04-IA",),
               {"num_ctx": 8192},
               "Appuie-toi sur tout l'historique de la conversation ; les informations données plus tôt restent valables.",
               "Mémoire et temps de calcul plus élevés (contexte plus long)", "Élargit la fenêtre de contexte"),
    Medicament("Cafeine-AI", "Stimulant léger", ("R40-IA",),
               {"num_predict": 256},
               "Va droit au but.", "Ne remplace pas un modèle plus petit ou une carte graphique ; effet limité",
               "Réduit la longueur générée ; le vrai traitement est matériel (quantification, GPU)"),
]

M = {m.nom: m for m in MEDICAMENTS}


def traitement_pour(code: str) -> Optional[Medicament]:
    """Médicament de première ligne pour un trouble."""
    for m in MEDICAMENTS:
        if code in m.indications:
            return m
    return None


def combiner(medicaments: List[Medicament]) -> dict:
    """Combine plusieurs médicaments en une ordonnance applicable.

    Interactions : pour la température et top_p, la dose la plus basse l'emporte (prudence) ;
    pour num_predict, le plafond le plus bas ; pour repeat_penalty et num_ctx, la plus haute ;
    les consignes s'additionnent. Retourne aussi la liste des interactions détectées.
    """
    options: Dict[str, float] = {}
    consignes: List[str] = []
    interactions: List[str] = []
    for m in medicaments:
        for k, v in m.options.items():
            if k in options and options[k] != v:
                if k in ("temperature", "top_p", "num_predict", "top_k"):
                    garde = min(options[k], v)
                elif k in ("repeat_penalty", "num_ctx", "repeat_last_n"):
                    garde = max(options[k], v)
                else:
                    garde = v
                interactions.append(f"{k} : {options[k]} et {v} prescrits, {garde} retenu")
                options[k] = garde
            else:
                options[k] = v
        if m.consigne:
            consignes.append(m.consigne)
    noms = [m.nom for m in medicaments]
    if "Sertraline-AI" in noms and ("Haloperidol-AI" in noms or "Lithium-AI" in noms):
        interactions.append("Sertraline-AI (température 0,7) neutralisée par un refroidissement plus fort : "
                            "la levée des refus passe alors par la consigne seule")
    return {"medicaments": noms, "options": options, "consigne": "\n".join(consignes),
            "interactions": interactions}
