"""
Module de gestion de la configuration.
Gère le chargement et la sauvegarde des paramètres de l'application.
"""

import os
import json
import math
import logging
import threading
from typing import Any, Optional

# Répertoire du script
SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
CONFIG_FILE = os.path.join(SCRIPT_DIR, "config.json")
STATS_FILE = os.path.join(SCRIPT_DIR, "stats.json")

# Configuration par défaut
DEFAULT_CONFIG = {
    "threshold": 8.0,
    "min_delay": 0.1,
    "max_delay": 1.5,
    "is_paused": False,
    "is_completely_disabled": False,
    "click_counter": 0,
    "inactivity_base": 7,
    "post_action_delay": 0.75,  # Délai après action de pêche pour ignorer les sons parasites
    "selected_app": "",
    "show_delay": True,
    "show_volume": True,
    "show_click_counter": True,
    "show_rate": True,
    "text_color": "Vert clair",
    "is_boost_mode": False,
    "max_recasts": 0,  # Relances sans poisson avant la pause automatique (0 = jamais)
    "human_profile": None
}

# Limites des réglages numériques (celles des curseurs de l'interface)
CONFIG_LIMITS = {
    "threshold": (0.0, 10.0),
    "min_delay": (0.0, 5.0),
    "max_delay": (0.0, 10.0),
    "post_action_delay": (0.0, 10.0),
    "inactivity_base": (3, 30),
    "max_recasts": (0, 50),
    "click_counter": (0, None),
}

# Une seule écriture à la fois (interface, clics et clavier sont des threads différents)
_write_lock = threading.Lock()


def read_json(path: str) -> Optional[dict]:
    """
    Lit un fichier JSON contenant un dictionnaire.

    Un fichier illisible est mis de côté (« .invalide ») au lieu d'être
    écrasé à la sauvegarde suivante.

    Returns:
        Le dictionnaire lu, ou None si le fichier est absent ou illisible.
    """
    if not os.path.exists(path):
        return None

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
        logging.error(f"Contenu inattendu dans {os.path.basename(path)}")
    except ValueError as e:
        logging.error(f"Fichier {os.path.basename(path)} illisible: {e}")
    except OSError as e:
        logging.error(f"Lecture impossible de {os.path.basename(path)}: {e}")
        return None

    try:
        os.replace(path, path + ".invalide")
    except OSError as e:
        logging.error(f"Impossible de mettre de côté {os.path.basename(path)}: {e}")
    return None


def write_json(path: str, data: dict, indent: int = 4) -> bool:
    """
    Écrit un fichier JSON en une seule fois.

    Le contenu passe par un fichier temporaire: une fermeture brutale ou
    deux sauvegardes simultanées ne laissent jamais un fichier à moitié écrit.

    Returns:
        True en cas de succès, False sinon.
    """
    temp_path = path + ".tmp"
    with _write_lock:
        try:
            content = json.dumps(data, indent=indent, ensure_ascii=False)
            with open(temp_path, "w", encoding="utf-8") as f:
                f.write(content)
            os.replace(temp_path, path)
            return True
        except (OSError, TypeError, ValueError, RuntimeError) as e:
            logging.error(f"Erreur lors de la sauvegarde de {os.path.basename(path)}: {e}")
            return False


def _clean_value(key: str, value: Any) -> Any:
    """Retourne la valeur si elle est utilisable, sinon celle par défaut."""
    default = DEFAULT_CONFIG[key]

    if key == "human_profile":
        return value if isinstance(value, dict) else default
    if isinstance(default, bool) or isinstance(default, str):
        return value if isinstance(value, type(default)) else default

    # Nombres (un booléen n'en est pas un)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return default
    low, high = CONFIG_LIMITS[key]
    value = max(low, value if high is None else min(high, value))
    return int(value) if isinstance(default, int) else float(value)


def load_config() -> dict:
    """
    Charge la configuration depuis le fichier JSON.
    Les réglages absents ou inutilisables prennent leur valeur par défaut.
    """
    saved = read_json(CONFIG_FILE) or {}
    config = {
        key: _clean_value(key, saved.get(key, default))
        for key, default in DEFAULT_CONFIG.items()
    }
    config["max_delay"] = max(config["max_delay"], config["min_delay"])
    return config


def save_config(config: dict) -> bool:
    """
    Sauvegarde la configuration dans le fichier JSON.
    Retourne True en cas de succès, False sinon.
    """
    return write_json(CONFIG_FILE, config)


def get_stats_file_path() -> str:
    """Retourne le chemin du fichier de statistiques."""
    return STATS_FILE


def get_config_file_path() -> str:
    """Retourne le chemin du fichier de configuration."""
    return CONFIG_FILE
