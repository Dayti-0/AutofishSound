"""
AutoFish Minecraft - Gestionnaire des fenetres overlay.
"""

import tkinter as tk
from typing import Optional, Callable, TYPE_CHECKING

from .ui_components import PixelIndicator, TransparentLabel, translate_color

if TYPE_CHECKING:
    from .app_state import AppState


class OverlayManager:
    """
    Gere les fenetres overlay (indicateur et affichage texte).

    Les overlays restent toujours au premier plan pour afficher
    l'etat de l'application.
    """

    def __init__(self, parent: tk.Tk, state: 'AppState', on_indicator_click: Callable):
        """
        Initialise le gestionnaire d'overlays.

        Args:
            parent: Fenetre parente Tkinter
            state: Etat de l'application
            on_indicator_click: Callback lors du clic sur l'indicateur
        """
        self.parent = parent
        self.state = state
        self.on_indicator_click = on_indicator_click

        # Variables Tkinter
        self.delay_label_var = tk.StringVar(value="Ready")

        # Fenetres
        self.indicator: Optional[PixelIndicator] = None
        self.delay_label: Optional[TransparentLabel] = None

    def create(self):
        """Cree les fenetres overlay."""
        self.indicator = PixelIndicator(self.parent, on_click=self.on_indicator_click)
        self.delay_label = TransparentLabel(
            self.parent,
            self.delay_label_var,
            fg_color=translate_color(self.state.display.text_color)
        )
        self.update_indicator_color()

    def update_indicator_color(self):
        """Met a jour la couleur de l'indicateur selon l'etat."""
        if self.indicator:
            self.indicator.set_status(self.state.get_status())

    def update_delay_text(self, text: str):
        """Met a jour le texte d'affichage."""
        self.delay_label_var.set(text)

    def update_text_color(self):
        """Met a jour la couleur du texte."""
        if self.delay_label:
            self.delay_label.set_color(translate_color(self.state.display.text_color))

    def destroy(self):
        """Detruit les fenetres overlay."""
        if self.indicator:
            self.indicator.destroy()
        if self.delay_label:
            self.delay_label.destroy()
