"""
Module des composants UI personnalisés.
Contient les widgets graphiques réutilisables.
"""

import tkinter as tk
import collections
from typing import Iterable, Optional


class VolumeGraphBar(tk.Canvas):
    """
    Widget graphique affichant l'historique du volume audio.

    Affiche une courbe de volume avec une ligne de seuil
    et un remplissage sous la courbe.
    """

    def __init__(
        self,
        master: Optional[tk.Widget] = None,
        width: int = 250,
        height: int = 120,
        history_size: int = 50,
        **kwargs
    ):
        """
        Initialise le graphique de volume.

        Args:
            master: Widget parent.
            width: Largeur du graphique.
            height: Hauteur du graphique.
            history_size: Nombre de valeurs à conserver.
            **kwargs: Arguments supplémentaires pour le Canvas.
        """
        super().__init__(master, **kwargs)
        self.configure(
            width=width,
            height=height,
            bg='white',
            highlightthickness=1
        )

        self._width = width
        self._height = height
        self._history_size = history_size
        self.history = collections.deque([0] * history_size, maxlen=history_size)
        self.threshold_value = 8.0

        # Couleurs
        self.line_color = '#4CAF50'
        self.fill_color = '#4CAF50'
        self.threshold_color = '#ff6666'
        self.grid_color = '#f0f0f0'

        self.draw()
        # Rattrape la courbe quand la fenêtre ou l'onglet réapparaît
        self.bind("<Map>", lambda e: self._update_curve())

    def add_value(self, value: float) -> None:
        """
        Ajoute une valeur à l'historique et redessine.

        Args:
            value: Valeur de volume (0-10).
        """
        self.add_values([value])

    def add_values(self, values: Iterable[float]) -> None:
        """
        Ajoute plusieurs valeurs à l'historique et redessine une seule fois.

        Args:
            values: Valeurs de volume (0-10), de la plus ancienne à la plus récente.
        """
        self.history.extend(values)
        # Fenêtre réduite: rien à dessiner
        if self.winfo_viewable():
            self._update_curve()

    def set_threshold(self, threshold: float) -> None:
        """
        Définit le seuil et redessine.

        Args:
            threshold: Nouvelle valeur de seuil (0-10).
        """
        self.threshold_value = threshold
        self._update_threshold()

    def draw(self) -> None:
        """Dessine le graphique complet."""
        self.delete("all")

        # Grille de fond
        self._draw_grid()

        # Ligne de seuil
        self._threshold_line = self.create_line(
            0, 0, 0, 0,
            fill=self.threshold_color,
            width=2,
            dash=(5, 2)
        )
        self._update_threshold()

        # Courbe principale et zone de remplissage sous la courbe
        self._curve_line = self.create_line(
            0, 0, 0, 0,
            fill=self.line_color,
            width=2,
            smooth=True
        )
        self._curve_fill = self.create_polygon(
            0, 0, 0, 0,
            fill=self.fill_color,
            stipple='gray50',
            outline=''
        )
        self._update_curve()

    def _draw_grid(self) -> None:
        """Dessine la grille de fond."""
        grid_spacing = self._height // 5
        for i in range(5):
            y = i * grid_spacing
            self.create_line(
                0, y, self._width, y,
                fill=self.grid_color,
                width=1
            )

    def _update_threshold(self) -> None:
        """Déplace la ligne de seuil."""
        threshold_y = self._height - (self.threshold_value * self._height / 10)
        self.coords(self._threshold_line, 0, threshold_y, self._width, threshold_y)

    def _update_curve(self) -> None:
        """Déplace la courbe de volume (sans recréer les éléments du dessin)."""
        points = []
        point_spacing = self._width / (self._history_size - 1)

        for i, value in enumerate(self.history):
            points.extend([i * point_spacing, self._height - (value * self._height / 10)])

        self.coords(self._curve_line, *points)
        self.coords(self._curve_fill, 0, self._height, *points, self._width, self._height)

    def clear(self) -> None:
        """Efface l'historique."""
        self.history = collections.deque(
            [0] * self._history_size,
            maxlen=self._history_size
        )
        self.draw()

    def set_colors(
        self,
        line_color: Optional[str] = None,
        fill_color: Optional[str] = None,
        threshold_color: Optional[str] = None
    ) -> None:
        """
        Définit les couleurs du graphique.

        Args:
            line_color: Couleur de la courbe.
            fill_color: Couleur de remplissage.
            threshold_color: Couleur de la ligne de seuil.
        """
        if line_color:
            self.line_color = line_color
        if fill_color:
            self.fill_color = fill_color
        if threshold_color:
            self.threshold_color = threshold_color
        self.draw()


class PixelIndicator(tk.Toplevel):
    """
    Indicateur visuel de statut sous forme de carré coloré.

    Reste toujours au premier plan et peut être cliqué.
    """

    # Couleurs de statut
    COLORS = {
        'active': 'green',
        'paused': 'red',
        'temp_pause': 'orange',
        'auto_pause': '#FFD700',  # Or/Jaune pour inventaire ou chat ouvert
        'disabled': 'grey'
    }

    def __init__(
        self,
        master: tk.Widget,
        size: int = 20,
        position: tuple = (5, 5),
        on_click: Optional[callable] = None
    ):
        """
        Initialise l'indicateur.

        Args:
            master: Widget parent.
            size: Taille du carré en pixels.
            position: Position (x, y) sur l'écran.
            on_click: Fonction appelée lors d'un clic.
        """
        super().__init__(master)

        self._size = size
        self._position = position
        self._on_click = on_click
        self._current_status = 'paused'
        self._keep_on_top_job = None

        # Configuration de la fenêtre
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.8)
        self.geometry(f"{size}x{size}+{position[0]}+{position[1]}")
        self.configure(bg=self.COLORS['paused'])

        # Bind du clic
        if on_click:
            self.bind("<Button-1>", lambda e: on_click())

        # Démarrer le maintien au premier plan
        self._keep_on_top()

    def set_status(self, status: str) -> None:
        """
        Change le statut et la couleur de l'indicateur.

        Args:
            status: Un de 'active', 'paused', 'temp_pause', 'auto_pause', 'disabled'.
        """
        if status in self.COLORS:
            self._current_status = status
            self.configure(bg=self.COLORS[status])

    def get_status(self) -> str:
        """
        Obtient le statut actuel.

        Returns:
            Statut actuel.
        """
        return self._current_status

    def _keep_on_top(self) -> None:
        """Force l'indicateur à rester au premier plan."""
        if self.winfo_exists():
            self.attributes("-topmost", True)
            self.lift()
            self._keep_on_top_job = self.after(1000, self._keep_on_top)

    def destroy(self) -> None:
        """Détruit l'indicateur proprement."""
        if self._keep_on_top_job:
            self.after_cancel(self._keep_on_top_job)
        super().destroy()


class TransparentLabel(tk.Toplevel):
    """
    Label flottant avec fond semi-transparent.

    Utilisé pour afficher des informations en overlay avec un fond
    gris foncé semi-transparent pour une meilleure lisibilité.
    """

    def __init__(
        self,
        master: tk.Widget,
        text_var: tk.StringVar,
        position: tuple = (30, 5),
        font: tuple = ('Arial', 11, 'bold'),
        fg_color: str = 'lime'
    ):
        """
        Initialise le label avec fond semi-transparent.

        Args:
            master: Widget parent.
            text_var: Variable StringVar liée au texte.
            position: Position (x, y) sur l'écran.
            font: Police de caractères.
            fg_color: Couleur du texte.
        """
        super().__init__(master)

        self._position = position
        self._keep_on_top_job = None

        # Configuration de la fenêtre
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.85)
        self.geometry(f"+{position[0]}+{position[1]}")

        # Couleur inutilisée pour la transparence du fond de fenêtre
        try:
            self.attributes('-transparentcolor', '#010101')
        except tk.TclError:
            pass  # Option propre à Windows
        self.configure(bg='#010101')

        # Créer le label avec fond gris foncé semi-transparent
        self.label = tk.Label(
            self,
            textvariable=text_var,
            font=font,
            bg='#1a1a1a',
            fg=fg_color,
            padx=6,
            pady=2
        )
        self.label.pack()

        # Démarrer le maintien au premier plan
        self._keep_on_top()

    def set_color(self, color: str) -> None:
        """
        Change la couleur du texte.

        Args:
            color: Nouvelle couleur.
        """
        self.label.config(fg=color)

    def _keep_on_top(self) -> None:
        """Force le label à rester au premier plan."""
        if self.winfo_exists():
            self.attributes("-topmost", True)
            self.lift()
            self._keep_on_top_job = self.after(1000, self._keep_on_top)

    def destroy(self) -> None:
        """Détruit le label proprement."""
        if self._keep_on_top_job:
            self.after_cancel(self._keep_on_top_job)
        super().destroy()


# Mapping des couleurs françaises vers les couleurs tkinter
COLORS_MAP = {
    "Rouge": "red",
    "Vert": "green",
    "Bleu": "blue",
    "Orange": "orange",
    "Violet": "purple",
    "Cyan": "cyan",
    "Rose": "magenta",
    "Jaune": "yellow",
    "Vert clair": "lime",
    "Marron": "brown",
    "Gris": "grey",
    "Blanc": "white"
}


def get_color_list() -> list:
    """
    Obtient la liste des noms de couleurs disponibles.

    Returns:
        Liste des noms de couleurs en français.
    """
    return list(COLORS_MAP.keys())


def translate_color(french_name: str) -> str:
    """
    Traduit un nom de couleur français en nom tkinter.

    Args:
        french_name: Nom de la couleur en français.

    Returns:
        Nom de la couleur pour tkinter.
    """
    return COLORS_MAP.get(french_name, "lime")
