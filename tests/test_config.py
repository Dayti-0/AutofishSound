"""Sauvegarde et lecture des reglages et des statistiques."""

import json
import os
import threading

from src import config_manager
from src.app_state import AppState
from src.human_behavior import HumanProfile
from src.stats_manager import StatsManager


def _ecrire(path, content):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)


def test_reglages_relus_apres_sauvegarde():
    state = AppState()
    state.detection.threshold = 6.5
    state.click_counter = 42
    assert config_manager.save_config(state.to_config_dict())

    reloaded = AppState()
    assert reloaded.detection.threshold == 6.5
    assert reloaded.click_counter == 42


def test_fichier_abime_mis_de_cote():
    _ecrire(config_manager.CONFIG_FILE, '{"click_counter": 12')

    assert config_manager.load_config() == config_manager.DEFAULT_CONFIG
    assert os.path.exists(config_manager.CONFIG_FILE + '.invalide')


def test_valeurs_inutilisables_remplacees():
    _ecrire(config_manager.CONFIG_FILE, json.dumps({
        'threshold': 'huit', 'min_delay': 3, 'max_delay': 1, 'is_paused': 'oui',
        'inactivity_base': 500, 'click_counter': 7, 'human_profile': [1], 'inconnu': 1,
    }))
    config = config_manager.load_config()

    assert config['threshold'] == 8.0
    assert (config['min_delay'], config['max_delay']) == (3.0, 3.0)
    assert config['is_paused'] is False
    assert config['inactivity_base'] == 30
    assert config['click_counter'] == 7
    assert config['human_profile'] is None
    assert 'inconnu' not in config


def test_sauvegardes_simultanees():
    threads = [
        threading.Thread(target=lambda n=n: [
            config_manager.save_config({'click_counter': n, 'texte': 'x' * 5000}) for _ in range(20)
        ])
        for n in range(6)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    with open(config_manager.CONFIG_FILE, encoding='utf-8') as f:
        assert json.load(f)['click_counter'] in range(6)
    assert not os.path.exists(config_manager.CONFIG_FILE + '.tmp')


def test_profil_avec_cles_inconnues():
    profile = HumanProfile.from_dict({'name': 'Fast', 'reaction_speed': 0, 'ancien': 1, 'consistency': 'x'})
    assert profile.name == 'Fast'
    assert profile.reaction_speed == 0.3
    assert profile.consistency == HumanProfile().consistency


def test_statistiques_relance_differente_d_un_poisson(tmp_path):
    path = str(tmp_path / 'stats.json')
    stats = StatsManager(path)
    stats.record_click(0.5, 'steady', True)
    stats.record_click(0.5, 'inactivity', False)

    totals = StatsManager(path).get_session_stats()
    assert (totals['clicks'], totals['fish'], totals['success_rate']) == (2, 1, 50.0)


def test_statistiques_abimees(tmp_path):
    path = str(tmp_path / 'stats.json')
    _ecrire(path, json.dumps({'total_clicks': 'beaucoup', 'hourly_distribution': [1], 'total_fish': 3}))
    stats = StatsManager(path)

    stats.record_click(0.5, 'steady')
    assert stats.stats['total_clicks'] == 1
    assert stats.stats['total_fish'] == 4


def test_session_enregistree_avec_son_record(tmp_path):
    path = str(tmp_path / 'stats.json')
    stats = StatsManager(path)
    stats.end_session()
    assert stats.stats['sessions'] == []

    for _ in range(3):
        stats.record_click(0.5, 'steady')
    stats.record_click(0.5, 'inactivity', False)
    stats.session_start -= 1800
    assert stats.get_fish_per_hour() == 6
    stats.end_session()

    saved = StatsManager(path)
    session = saved.stats['sessions'][0]
    assert (session['fish'], session['clicks'], session['duration']) == (3, 4, 1800)
    assert saved.stats['total_runtime'] == 1800
    saved.record_click(0.5, 'steady')
    assert saved.get_session_stats()['session_fish'] == 1
    assert saved.get_session_stats()['best_session'] == 3
