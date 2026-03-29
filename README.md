# Dofus Retro Window Manager

Application Windows pour gérer intelligemment les fenêtres Dofus Retro : détection automatique, synchronisation des clics, gestion des layouts et système de profils complet.

## Fonctionnalités

- **Détection automatique** des fenêtres Dofus Retro
- **Synchronisation des clics** entre fenêtres (Leader/Followers)
- **Gestion des layouts** (Grille, Horizontal, Vertical, Cascade)
- **Zones intelligentes** (exclues/autorisées)
- **Mode Combat** pour synchronisation ciblée
- **Groupes de fenêtres** indépendants
- **Raccourcis clavier** globaux configurables
- **Profils utilisateurs** (PvM, Combat, Banque, Custom)
- **Monitoring temps réel**

## Installation

### Prérequis
- Python 3.10 ou supérieur
- Windows 10/11

### Installation des dépendances

```bash
pip install -r requirements.txt
```

## Utilisation

### Lancement

```bash
python main.py
```

### Compilation en .exe

```bash
pyinstaller --onefile --windowed --name "DofusManager" --icon=resources/icons/app.ico main.py
```

L'exécutable sera créé dans le dossier `dist/`.

## Configuration

Les fichiers de configuration peuvent être stockés :
- Dans `%APPDATA%/DofusManager/` (mode standard)
- À côté de l'exécutable dans `./config/` (mode portable)

## Raccourcis par défaut

| Raccourci | Action |
|-----------|--------|
| F9 | Activer/Désactiver synchronisation |
| F10 | Fenêtre suivante |
| F11 | Changer de leader |
| F12 | Panic Stop (arrêt d'urgence) |

## Structure du projet

```
dofus-manager/
├── main.py                 # Point d'entrée
├── requirements.txt        # Dépendances
├── src/
│   ├── core/              # Logique métier
│   ├── ui/                # Interface graphique
│   ├── models/            # Modèles de données
│   └── utils/             # Utilitaires
└── resources/             # Ressources (icônes)
```

## Licence

Usage personnel uniquement.

