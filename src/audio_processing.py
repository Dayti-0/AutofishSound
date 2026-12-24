"""
Module de traitement audio.
Gère la détection et l'analyse du volume des applications.
"""

import logging
import time
from typing import List, Optional

import numpy as np
import psutil
import comtypes
from pycaw.pycaw import AudioUtilities, IAudioMeterInformation

EXCLUDED_APPS = {"System", "Registry", "svchost.exe", "RuntimeBroker.exe"}


def init_audio_thread() -> None:
    """Prépare le thread courant à lire l'audio (COM s'initialise par thread)."""
    comtypes.CoInitialize()


def _get_session_name(session) -> Optional[str]:
    """Retourne le nom du processus d'une session audio, None s'il n'existe plus."""
    try:
        return session.Process.name() if session.Process else None
    except psutil.Error:
        return None


def get_running_applications() -> list:
    """
    Récupère la liste des applications en cours d'exécution qui produisent du son.

    Returns:
        Liste triée des noms d'applications audio actives (vide sans carte son).
    """
    try:
        names = {_get_session_name(session) for session in AudioUtilities.GetAllSessions()}
    except Exception as e:
        logging.error(f"Lecture des applications audio impossible: {e}")
        return []

    return sorted(name for name in names if name and name not in EXCLUDED_APPS)


class AppVolumeMeter:
    """
    Lit le volume d'une application plusieurs fois par seconde.

    Lister les sessions audio de Windows est lent: les compteurs trouvés sont
    gardés et la liste n'est refaite que toutes les REFRESH_SECONDS secondes.
    À utiliser depuis un seul thread.
    """

    REFRESH_SECONDS = 2.0

    def __init__(self):
        """Initialise le lecteur sans application."""
        self._process_name: Optional[str] = None
        self._meters: List = []
        self._next_refresh: float = 0.0

    def read(self, process_name: str) -> Optional[float]:
        """
        Lit le niveau de volume actuel d'une application.

        Args:
            process_name: Nom du processus de l'application.

        Returns:
            Niveau de volume (0.0 à 1.0) ou None si l'application n'est pas trouvée.
        """
        now = time.monotonic()
        if process_name != self._process_name or now >= self._next_refresh:
            self._refresh(process_name)
            self._next_refresh = now + self.REFRESH_SECONDS

        if not self._meters:
            return None

        try:
            # Une application peut avoir plusieurs sessions: la plus forte compte
            return max(meter.GetPeakValue() for meter in self._meters)
        except Exception:
            # Session fermée ou sortie audio changée: liste refaite à la prochaine lecture
            self._next_refresh = 0.0
            raise

    def _refresh(self, process_name: str) -> None:
        """Recherche les compteurs de volume de l'application."""
        self._process_name = process_name
        self._meters = [
            session._ctl.QueryInterface(IAudioMeterInformation)
            for session in AudioUtilities.GetAllSessions()
            if _get_session_name(session) == process_name
        ]


def get_app_volume(process_name: str) -> Optional[float]:
    """
    Récupère le niveau de volume actuel d'une application.

    Pour des lectures répétées, utiliser AppVolumeMeter.

    Args:
        process_name: Nom du processus de l'application.

    Returns:
        Niveau de volume (0.0 à 1.0) ou None si l'application n'est pas trouvée.
    """
    return AppVolumeMeter().read(process_name)


def volume_to_db(volume: float) -> float:
    """
    Convertit un volume linéaire en décibels.

    Args:
        volume: Niveau de volume linéaire (0.0 à 1.0).

    Returns:
        Valeur en décibels (-100 pour silence, 0 pour volume max).
    """
    if volume <= 0:
        return -100
    return 20 * np.log10(volume)


def db_to_normalized_scale(db: float) -> float:
    """
    Convertit une valeur en décibels vers une échelle normalisée 0-10.

    Args:
        db: Valeur en décibels.

    Returns:
        Valeur normalisée entre 0 et 10.
    """
    return max(0, min(10, (db + 50) / 6))


def get_normalized_volume(process_name: str) -> Optional[float]:
    """
    Récupère le volume normalisé (0-10) d'une application.

    Args:
        process_name: Nom du processus de l'application.

    Returns:
        Volume normalisé (0-10) ou None si l'application n'est pas trouvée.
    """
    volume = get_app_volume(process_name)
    if volume is not None:
        db = volume_to_db(volume)
        return db_to_normalized_scale(db)
    return None
