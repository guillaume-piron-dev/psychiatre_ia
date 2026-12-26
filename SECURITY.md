# Sécurité

Seule la dernière version publiée est corrigée.

Pour signaler une faille, utilise le [signalement privé de GitHub](https://github.com/guillaume-piron-dev/psychiatre_ia/security/advisories/new) plutôt qu'une issue publique.

Ce que l'application garantit : écoute sur `127.0.0.1` seulement, en-tête `Host` vérifié, en-tête obligatoire sur toute écriture, politique de contenu stricte, réponses des modèles affichées comme du texte. Un contournement de l'un de ces points est une faille.
