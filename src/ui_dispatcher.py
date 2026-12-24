"""
AutoFish Minecraft - Passage des actions vers le thread de l'interface.
"""

import queue
import logging
import tkinter as tk
from typing import Callable


class UiDispatcher:
    """
    Execute dans le thread de l'interface ce que demandent les autres threads.

    Tkinter ne supporte pas les appels venant d'un autre thread (volume, clics,
    clavier): ils pouvaient ralentir ou bloquer la fenetre, surtout a la fermeture.
    """

    POLL_MS = 40

    def __init__(self, root: tk.Misc):
        """
        Initialise le passage.

        Args:
            root: Fenetre principale Tkinter
        """
        self.root = root
        self._actions = queue.SimpleQueue()
        self._job = None

    def start(self):
        """Commence a executer les actions demandees."""
        self._run_pending()

    def stop(self):
        """Arrete d'executer les actions."""
        if self._job:
            self.root.after_cancel(self._job)
            self._job = None

    def post(self, action: Callable, *args):
        """Demande l'execution d'une action (depuis n'importe quel thread)."""
        self._actions.put((action, args))

    def _run_pending(self):
        """Execute les actions en attente."""
        # Reprogramme d'abord: une boite de dialogue ouverte par une action
        # n'arrete pas les suivantes
        self._job = self.root.after(self.POLL_MS, self._run_pending)

        # Seulement celles deja presentes, pour rendre la main a l'interface
        for _ in range(self._actions.qsize()):
            try:
                action, args = self._actions.get_nowait()
            except queue.Empty:
                return
            try:
                action(*args)
            except Exception as e:
                logging.error(f"Erreur interface: {e}")
