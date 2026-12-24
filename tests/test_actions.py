"""Clics, pauses et raccourcis clavier (aucun vrai clic n'est envoye)."""

import threading
import time

import pytest

from conftest import FakeKey, FakeKeyCode
from src import click_handler, keyboard_handler
from src.app_state import AppState
from src.click_handler import ClickHandler
from src.human_behavior import HumanLikeRandomizer, HumanProfile
from src.keyboard_handler import KeyboardHandler
from src.stats_manager import StatsManager


@pytest.fixture
def handler(windows, monkeypatch):
    """Gestionnaire de clics sur une fausse fenetre, sans attente."""
    state = AppState()
    state.selected_app, state.app_pid = 'javaw.exe', 7
    windows.windows = {1: 7}
    handler = ClickHandler(state, HumanLikeRandomizer(HumanProfile()), StatsManager())
    handler.pendant_attente = lambda: None
    monkeypatch.setattr(click_handler.time, 'sleep', lambda seconds: handler.pendant_attente())
    return handler


def test_poisson_attrape_et_ligne_relancee(handler, windows):
    handler.perform_double_right_click()
    assert windows.clicks == 2
    assert handler.state.click_counter == 1
    assert handler.stats_manager.stats['total_fish'] == 1


def test_relance_non_comptee_comme_poisson(handler, windows):
    handler.perform_single_right_click()
    assert windows.clicks == 1
    assert handler.state.click_counter == 0
    assert handler.stats_manager.stats['total_clicks'] == 1
    assert handler.stats_manager.stats['total_fish'] == 0


@pytest.mark.parametrize('action', ['perform_double_right_click', 'perform_single_right_click'])
def test_pause_pendant_l_attente_annule_le_clic(handler, windows, action):
    handler.pendant_attente = lambda: setattr(handler.state, 'is_chat_open', True)
    getattr(handler, action)()
    assert windows.clicks == 0
    assert handler.stats_manager.stats['total_clicks'] == 0


def test_clic_de_test_en_pause_non_compte(handler, windows):
    handler.state.is_paused = True
    handler.perform_test_click()
    assert windows.clicks == 1
    assert handler.stats_manager.stats['total_clicks'] == 0


def test_une_seule_action_a_la_fois(handler, windows):
    entree, sortie = threading.Event(), threading.Event()

    def attendre():
        entree.set()
        sortie.wait(5)

    handler.pendant_attente = attendre
    thread = threading.Thread(target=handler.perform_double_right_click)
    thread.start()
    assert entree.wait(5)
    handler.perform_single_right_click()
    assert windows.clicks == 0
    sortie.set()
    thread.join(5)
    assert windows.clicks == 2


def test_fenetre_absente(handler, windows):
    windows.windows = {}
    handler.perform_double_right_click()
    assert windows.clicks == 0
    assert handler.state.click_counter == 0


# === Pause automatique ===

def test_pause_apres_trop_de_relances(handler, windows):
    arrets = []
    handler.on_auto_stop = lambda: arrets.append(1)
    handler.state.max_recasts = 3
    for _ in range(2):
        handler.perform_single_right_click()
    handler.perform_double_right_click()  # Un poisson remet le compte a zero
    for _ in range(5):
        handler.perform_single_right_click()

    assert handler.state.is_paused
    assert arrets == [1]
    assert windows.clicks == 2 + 2 + 3

    handler.state.toggle_pause()
    handler.perform_single_right_click()
    assert not handler.state.is_paused


def test_pause_automatique_desactivee_par_defaut(handler):
    for _ in range(60):
        handler.perform_single_right_click()
    assert not handler.state.is_paused


# === Pause temporaire ===

def test_pause_temporaire_respecte_sa_duree(monkeypatch):
    state = AppState()
    maintenant = time.time()
    monkeypatch.setattr('src.app_state.time.time', lambda: maintenant)
    state.start_temp_pause(60)
    assert state.get_status() == 'temp_pause'

    maintenant += 30
    assert not state.update_temp_pause()
    assert state.temp_pause_remaining == pytest.approx(30)

    maintenant += 31
    assert state.update_temp_pause()
    assert state.is_action_allowed()
    assert not state.update_temp_pause()


# === Clavier ===

@pytest.fixture
def clavier():
    """Gestionnaire de clavier avec le journal des raccourcis utilises."""
    state = AppState()
    state.is_app_in_foreground = True
    appels = []
    handler = KeyboardHandler(
        state,
        on_toggle_pause=lambda: appels.append('pause'),
        on_toggle_disable=lambda: appels.append('off'),
        on_temp_pause=lambda seconds: appels.append(seconds),
        on_test_click=lambda: appels.append('test'),
        on_state_change=lambda: None,
    )
    handler.appels = appels
    return handler


def _taper(handler, *keys):
    for key in keys:
        handler._on_key_press(key if isinstance(key, FakeKey) else FakeKeyCode(key))
        handler._on_key_release(key)


def test_raccourcis(clavier):
    _taper(clavier, FakeKey.f8, FakeKey.f9, FakeKey.f10, FakeKey.f11)
    assert clavier.appels == ['pause', 'off', 15, 'test']


def test_touche_maintenue_comptee_une_fois(clavier):
    for _ in range(10):
        clavier._on_key_press(FakeKey.f8)
    clavier._on_key_release(FakeKey.f8)
    clavier._on_key_press(FakeKey.f8)
    assert clavier.appels == ['pause', 'pause']


def test_relachement_manque(clavier, monkeypatch):
    clavier._on_key_press(FakeKey.f8)
    plus_tard = time.monotonic() + 5
    monkeypatch.setattr(keyboard_handler.time, 'monotonic', lambda: plus_tard)
    clavier._on_key_press(FakeKey.f8)
    assert clavier.appels == ['pause', 'pause']


def test_chat_et_inventaire(clavier):
    state = clavier.state
    _taper(clavier, 't', 'e', '/')
    assert state.is_chat_open and not state.is_inventory_open
    state.last_activity_time = 0
    _taper(clavier, FakeKey.enter)
    assert state.is_action_allowed()
    assert time.time() - state.last_activity_time < 5

    _taper(clavier, 'E')
    assert state.get_status() == 'auto_pause'
    _taper(clavier, FakeKey.esc)
    assert state.is_action_allowed()


def test_touches_ignorees_hors_du_jeu(clavier):
    clavier.state.is_app_in_foreground = False
    _taper(clavier, 't', 'e')
    assert clavier.state.is_action_allowed()
