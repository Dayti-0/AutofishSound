"""Ouverture reelle de la fenetre (avec un faux jeu)."""

import gc
import json
import threading
import time
import tkinter as tk

import psutil
import pytest

from conftest import FakeSession
from src import config_manager


@pytest.fixture
def app(audio, windows, monkeypatch, request):
    """Application ouverte, reliee a un faux jeu silencieux."""
    import main

    # Textes agrandis par Windows (1.5 = 150 %)
    agrandissement = getattr(request, 'param', 1.0)
    original = tk.Tk.__init__

    def agrandir(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self.tk.call('tk', 'scaling', self.tk.call('tk', 'scaling') * agrandissement)

    monkeypatch.setattr(tk.Tk, '__init__', agrandir)

    try:
        tk.Tk().destroy()
    except tk.TclError as e:
        pytest.skip(f"Pas d'ecran: {e}")

    process = psutil.Process()
    audio.sessions = [FakeSession(process.name(), 0.0, process.pid)]
    windows.windows = {1: process.pid}
    with open(config_manager.CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump({'selected_app': process.name(), 'inactivity_base': 30, 'max_delay': 0.2}, f)

    app = main.AutoFishApp()
    app.erreurs = []
    app.report_callback_exception = lambda *error: app.erreurs.append(error)
    yield app
    if app.state.is_running:
        app.on_closing()
    assert app.erreurs == []
    del app
    gc.collect()  # Les variables Tk doivent disparaitre dans ce thread


def _attendre(app, condition, seconds=5):
    """Fait vivre la fenetre jusqu'a ce que la condition soit vraie."""
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        if condition():
            return True
        time.sleep(0.005)
    return False


def test_poisson_affiche_et_sauvegarde(app, audio, windows):
    assert _attendre(app, lambda: len(app.state.volume_history) == 10)
    assert app.overlay.indicator.get_status() == 'active'

    audio.sessions[0].peak = 0.9
    assert _attendre(app, lambda: app.state.click_counter == 1)
    audio.sessions[0].peak = 0.0
    assert windows.clicks == 2
    assert _attendre(app, lambda: app.overlay.delay_label_var.get() != 'Ready')
    assert _attendre(app, lambda: config_manager.load_config()['click_counter'] == 1)


def test_pause_depuis_un_autre_thread(app):
    thread = threading.Thread(target=app.toggle_pause)
    thread.start()
    thread.join()
    assert app.state.is_paused
    assert _attendre(app, lambda: app.overlay.indicator.get_status() == 'paused')
    assert _attendre(app, lambda: config_manager.load_config()['is_paused'])


def test_calibration_terminee_meme_en_pause(app, monkeypatch):
    messages = []
    monkeypatch.setattr('main.messagebox.showinfo', lambda *args: messages.append(args))
    monkeypatch.setattr('main.messagebox.showwarning', lambda *args: messages.append(args))
    app.state.is_paused = True
    app.auto_calibrator.calibration_duration = 0.5

    app.start_auto_calibration()
    assert str(app.ui.calibration_button['state']) == 'disabled'
    assert _attendre(app, lambda: messages)
    assert str(app.ui.calibration_button['state']) == 'normal'
    assert not app.calibration_window.winfo_exists()


def test_fermeture_rapide_et_sauvegarde(app):
    app.update()
    app.state.detection.threshold = 5.5
    start = time.time()
    app.on_closing()
    assert time.time() - start < 1
    assert config_manager.load_config()['threshold'] == 5.5


@pytest.mark.parametrize('app', [1.0, 1.5], indirect=True)
def test_tous_les_textes_tiennent_dans_la_fenetre(app):
    app.update()
    if app.winfo_reqheight() > app.winfo_height():
        pytest.skip("Ecran trop petit pour cet agrandissement")

    def controler(widget):
        for child in widget.winfo_children():
            if child.winfo_toplevel() is app and child.winfo_viewable():
                assert child.winfo_reqwidth() <= child.winfo_width() + 1, child
                assert child.winfo_reqheight() <= child.winfo_height() + 1, child
                controler(child)

    notebook = next(w for w in app.winfo_children() if w.winfo_class() == 'TNotebook')
    for tab in notebook.tabs():
        notebook.select(tab)
        app.update()
        controler(app)


def test_reglages_et_etat_visibles_sur_un_petit_ecran(app, monkeypatch):
    monkeypatch.setattr(app, 'winfo_screenheight', lambda: app.winfo_reqheight() + 20)
    app._fit_window()
    app.update()
    assert app.winfo_height() < app.winfo_reqheight()

    bottom = app.winfo_rooty() + app.winfo_height()
    for widget in (app.ui.inactivity_scale, app.ui.status_label, app.ui.target_label):
        assert widget.winfo_height() >= widget.winfo_reqheight()
        assert widget.winfo_rooty() + widget.winfo_height() <= bottom


def test_etat_en_bas_de_la_fenetre(app):
    def etat():
        app._update_indicator()
        return app.ui.status_label['text'], app.ui.target_label['text']

    nom = app.state.selected_app
    assert etat() == ('ACTIF', nom)
    app.start_temp_pause(15)
    assert etat() == ('PAUSE 15 s', nom)
    app.state.app_pid = None
    assert etat()[1] == f"{nom} pas lance"
