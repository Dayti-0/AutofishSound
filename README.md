# AutoFish Minecraft

Pêche automatique pour Minecraft sous Windows : l'application écoute le son du jeu, remonte la ligne quand un poisson mord, puis la relance.

## Installation

1. Installer [Python](https://www.python.org/downloads/) 3.9 ou plus récent, en cochant « Add Python to PATH ».
2. Dans le dossier du projet : `pip install -r requirements.txt`
3. Installer dans Minecraft le pack de ressources `§dSOUND§bPACK.zip` fourni.
4. Lancer `run.bat` (ou `python main.py`).

## Utilisation

1. Lancer Minecraft, puis le choisir dans la liste « Application » (`javaw.exe` en général). « Actualiser » relit la liste. Si le jeu est fermé puis relancé, il est retrouvé tout seul.
2. Régler le seuil, ou lancer l'auto-calibration (onglet Profils) et pêcher à la main pendant 30 secondes.
3. L'état et le jeu suivi sont affichés en bas de la fenêtre.

| Touche | Action |
|--------|--------|
| F8 | Pause / reprise |
| F9 | Désactiver / réactiver |
| F10 | Pause de 15 secondes |
| F11 | Clic de test (même en pause, non compté) |

La pêche s'arrête aussi d'elle-même quand l'inventaire (E) ou le chat (T, /, :) est ouvert dans le jeu.

**Pause automatique** (onglet Options) : met en pause après un nombre choisi de relances sans aucun poisson, par exemple si la canne est cassée ou si la connexion est perdue. Réglée sur « jamais » au départ.

Les clics automatiques sont interdits sur certains serveurs : lire leur règlement avant de s'en servir.

## Fichiers personnels

Les réglages sont dans `src/config.json` et les statistiques dans `src/stats.json`. Ils restent sur l'ordinateur. Un fichier abîmé est renommé en `.invalide` et l'application repart avec les valeurs de départ.

## Tests

```bash
pip install pytest
python -m pytest
```

Les tests remplacent Windows, le son et le clavier par des faux : aucun vrai clic n'est envoyé.
