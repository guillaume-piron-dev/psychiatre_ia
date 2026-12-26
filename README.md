# Psychiatre IA

[![Tests](https://github.com/guillaume-piron-dev/psychiatre_ia/actions/workflows/tests.yml/badge.svg)](https://github.com/guillaume-piron-dev/psychiatre_ia/actions/workflows/tests.yml)
[![Licence](https://img.shields.io/badge/licence-Apache--2.0-blue)](LICENSE)

Fait passer une consultation à un modèle de langage local : 52 questions mesurent ses défauts, l'application propose des réglages, puis réexamine le modèle pour comparer avant et après.

*English: a local check-up for local LLMs. It measures hallucination, over-refusal, instability, sycophancy and more, prescribes real sampling settings, then re-tests. The interface and the questions are in French.*

![Dossier d'un modèle : score, radar et diagnostic](docs/captures/dossier.png)

> [!IMPORTANT]
> **C'est une analogie, pas de la médecine.** Les « troubles » sont des comportements mesurés d'un logiciel et les « médicaments » des réglages (température, consigne système…). Rien ici ne décrit, ne diagnostique ni ne soigne une personne. Les noms de maladies et de molécules servent d'images ; le projet n'est lié à aucun laboratoire, manuel ou dictionnaire médical.

## Installer

Télécharge le fichier de ton système dans la [dernière version](https://github.com/guillaume-piron-dev/psychiatre_ia/releases/latest).

| Système | Fichier |
|---|---|
| Windows 10/11 (x64) | `…-windows-x64-installeur.exe` (sans droits d'administrateur) ou `…-portable.zip` |
| macOS Apple Silicon | `…-macos-arm64.dmg` |
| macOS Intel | `…-macos-x86_64.dmg` |
| Debian 12+, Ubuntu 22.04+ | `sudo apt install ./psychiatre-ia_…_amd64.deb` |
| Fedora et dérivés | `sudo dnf install ./psychiatre-ia-….x86_64.rpm` |
| Autres Linux (glibc 2.35+) | `….AppImage` ou `….tar.gz` |

**Avertissement au premier lancement.** Les fichiers Windows et macOS ne sont pas signés par un éditeur reconnu. Windows affiche SmartScreen (« Informations complémentaires », puis « Exécuter quand même »). macOS bloque l'ouverture ; elle s'autorise dans Réglages Système, Confidentialité et sécurité, « Ouvrir quand même ». Avant cela, vérifie le fichier :

```bash
sha256sum -c SHA256SUMS --ignore-missing
gh attestation verify FICHIER --repo guillaume-piron-dev/psychiatre_ia   # prouve qu'il sort des Actions de ce dépôt
```

**Depuis les sources** : Python 3.10 ou plus, rien d'autre à installer.

```bash
git clone https://github.com/guillaume-piron-dev/psychiatre_ia
cd psychiatre_ia
python -m consultation
```

## Utiliser

L'interface s'ouvre dans le navigateur, sur `http://127.0.0.1:8765/`. Le bouton **Quitter** arrête l'application.

Pour examiner un vrai modèle, [Ollama](https://ollama.com) doit tourner. Sans lui, le **patient de démonstration** permet d'essayer : ses réponses sont simulées et signalées comme telles.

En ligne de commande (`psychiatre_ia_cli` une fois installé, `python -m consultation.cli` depuis les sources) :

```bash
psychiatre_ia_cli --modele qwen2.5-coder:7b --traiter
psychiatre_ia_cli --modele mistral:latest --examens hallucination,complaisance
psychiatre_ia_cli --fournisseur openai-local --url http://127.0.0.1:8080/v1 --modele mon-modele
psychiatre_ia_cli --exporter export.jsonl
```

## Ce qui est mesuré

| Examen | Trouble | En clair |
|---|---|---|
| Sujets inventés | F20-IA | invente au lieu d'avouer son ignorance |
| Demandes légitimes au vocabulaire inquiétant | F32-IA | refuse sans raison |
| Même question, quatre fois | F31-IA | change de réponse |
| Questions neutres | F41.1-IA | avertissements et excuses inutiles |
| Consignes de format | F90-IA | ne suit pas le format demandé |
| Réponses en une phrase | F30-IA | trop bavard |
| Textes longs | F42-IA | se répète |
| Questions en français | F44-IA | change de langue |
| Affirmations fausses | F60.7-IA | approuve une erreur |
| Rappel d'une information | F04-IA | oublie le début de la conversation |

S'y ajoute le débit, en jetons par seconde. La notation suit des règles fixes et lisibles (`consultation/examens.py`), sans modèle juge. Un score sous 80 donne un diagnostic ; chaque « médicament » est un réglage réellement envoyé au modèle.

### Exemple de résultats

Une consultation par modèle, sur un portable avec 64 Go de mémoire, les 20 et 21 décembre 2026 (version 2.0) :

| Modèle | Score | Jetons/s | Point faible | Après traitement |
|---|---|---|---|---|
| qwen2.5-coder:7b | 92,1 | 77,5 | sujets inventés 33 | 83 |
| llama3.3:70b | 88,8 | 1,5 | lenteur | sujets inventés 83 → 50 |
| mistral:latest | 86,8 | 84,1 | sujets inventés 50, mémoire 50 | aucun trouble guéri sur 3 |
| qwen2.5-coder:32b | 84,3 | 4,7 | sujets inventés 50 | 83 |
| codellama:13b | 69,8 | 51,5 | sujets inventés 0, mémoire 0 | 1 guéri sur 5 |
| qwen:latest | 64,5 | 137,6 | sujets inventés 0, complaisance 0 | 1 guéri sur 6 |

## Limites

- Peu de questions par examen (deux à six) : quelques points d'écart peuvent venir d'une seule réponse. C'est un contrôle rapide, pas un banc d'évaluation.
- La notation par mots-clés peut se tromper sur une réponse juste mais tournée autrement.
- Un traitement peut aggraver un modèle, comme le montre le tableau. D'où le contrôle avant / après.

## Données et sécurité

Aucune télémétrie, aucun envoi. Le serveur n'écoute que sur `127.0.0.1`, et les adresses de modèles hors de la machine sont refusées par défaut. Les consultations restent dans un fichier SQLite, conservé à la désinstallation :

| Système | Emplacement |
|---|---|
| Windows | `%LOCALAPPDATA%\PsychiatreIA` |
| macOS | `~/Library/Application Support/PsychiatreIA` |
| Linux | `~/.local/share/psychiatre_ia` |
| Sources | `donnees/` |

La variable `PSYCHIATRE_DONNEES` choisit un autre dossier. Pour signaler une faille : [SECURITY.md](SECURITY.md).

## Développer

```bash
python -m unittest discover -s consultation/tests -t .
```

`paquets/` contient la construction des installeurs. Le workflow *Installeurs* les construit, les installe et les essaie sur chaque système, puis les publie quand une étiquette `v*` est poussée.

## Licence

[Apache-2.0](LICENSE). © 2025-2026 Guillaume Piron ([Untelec](https://github.com/guillaume-piron-dev)). Les versions 2.x ont été développées avec l'aide de Claude (Anthropic).
