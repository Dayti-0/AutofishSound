"""Lecture du volume, detection des poissons, calibration et delais."""

import statistics

import psutil
import pytest

from conftest import FakeSession
from src import audio_processing, monitoring
from src.app_state import AppState
from src.audio_processing import AppVolumeMeter, db_to_normalized_scale, get_running_applications, volume_to_db
from src.calibration import AutoCalibrator
from src.human_behavior import HumanLikeRandomizer, HumanProfile
from src.monitoring import InactivityMonitor, VolumeMonitor
from src.window_management import get_process_id_by_name, is_process_running

SILENCE, POISSON = 0.0, 0.9


class ImmediateThread:
    """Execute la cible tout de suite, dans le thread du test."""

    def __init__(self, target, daemon=None):
        self.target = target

    def start(self):
        self.target()


@pytest.fixture
def monitor(audio, monkeypatch):
    """Moniteur de volume pret a peche, avec la liste des declenchements."""
    monkeypatch.setattr(monitoring.threading, 'Thread', ImmediateThread)
    state = AppState()
    state.selected_app, state.app_pid = 'javaw.exe', 1
    audio.sessions = [FakeSession('javaw.exe', SILENCE)]
    monitor = VolumeMonitor(state, AutoCalibrator(), lambda: monitor.poissons.append(1), lambda level: None)
    monitor.poissons = []
    return monitor


def _ecouter(monitor, audio, *peaks):
    for peak in peaks:
        audio.sessions[0].peak = peak
        monitor._check_volume()


def test_un_son_fort_declenche_un_seul_poisson(monitor, audio):
    _ecouter(monitor, audio, *[SILENCE] * 10, POISSON, POISSON, POISSON)
    assert len(monitor.poissons) == 1


@pytest.mark.parametrize('pause', ['is_paused', 'is_chat_open', 'is_inventory_open', 'is_completely_disabled'])
def test_rien_pendant_une_pause(monitor, audio, pause):
    setattr(monitor.state, pause, True)
    _ecouter(monitor, audio, *[SILENCE] * 10, POISSON, POISSON, POISSON)
    assert monitor.poissons == []


def test_volume_affiche_pendant_une_pause(monitor, audio):
    monitor.state.is_paused = True
    _ecouter(monitor, audio, 0.1)
    assert monitor.state.current_volume_level == pytest.approx(5.0)


def test_calibration_possible_en_pause(monitor, audio):
    monitor.state.is_paused = True
    monitor.calibrator.start_calibration(lambda threshold: None)
    _ecouter(monitor, audio, 0.1, 0.2)
    assert monitor.calibrator.get_sample_count() == 2


def test_jeu_relance_retrouve(monitor):
    process = psutil.Process()
    monitor.state.selected_app, monitor.state.app_pid = process.name(), 999999999
    monitor.state.is_chat_open = True
    monitor._update_target()
    assert is_process_running(monitor.state.app_pid, process.name())
    assert not monitor.state.is_chat_open


def test_pas_de_relance_sans_application():
    state = AppState()
    assert not InactivityMonitor(state, AutoCalibrator(), None)._should_check_inactivity()
    state.app_pid = 1
    assert InactivityMonitor(state, AutoCalibrator(), None)._should_check_inactivity()


def test_liste_audio_gardee_entre_deux_lectures(audio):
    audio.sessions = [FakeSession('autre.exe', 1.0), FakeSession('javaw.exe', 0.1), FakeSession('javaw.exe', 0.4)]
    meter = AppVolumeMeter()
    assert [meter.read('javaw.exe') for _ in range(20)] == [0.4] * 20
    assert audio.calls == 1
    assert meter.read('absent.exe') is None


def test_sans_carte_son(audio):
    audio.error = OSError('aucun peripherique')
    assert get_running_applications() == []


def test_processus_disparu_ignore(audio):
    class Disparu:
        def name(self):
            raise psutil.NoSuchProcess(1)

    audio.sessions = [FakeSession('javaw.exe'), FakeSession('svchost.exe'), FakeSession('x')]
    audio.sessions[2].Process = Disparu()
    assert get_running_applications() == ['javaw.exe']


def test_processus_avec_fenetre_prefere(windows, monkeypatch):
    class Process:
        def __init__(self, pid):
            self.info = {'pid': pid, 'name': 'javaw.exe'}

    monkeypatch.setattr(psutil, 'process_iter', lambda attrs: [Process(10), Process(20)])
    windows.windows = {5: 20}
    assert get_process_id_by_name('JAVAW.EXE') == 20
    assert get_process_id_by_name('') is None


def test_echelle_de_volume():
    assert db_to_normalized_scale(volume_to_db(0)) == 0
    assert db_to_normalized_scale(volume_to_db(1)) == pytest.approx(50 / 6)
    assert audio_processing.volume_to_db(1) == 0


# === Calibration ===

def _calibrer(samples):
    """Calibre avec des couples (niveau, est un pic), puis laisse passer le temps."""
    resultats = []
    calibrator = AutoCalibrator()
    calibrator.start_calibration(resultats.append)
    for level, is_peak in samples:
        calibrator.add_sample(level, is_peak)
    calibrator.update()
    assert calibrator.is_calibrating

    calibrator.start_time -= calibrator.calibration_duration
    calibrator.update()
    assert not calibrator.is_calibrating
    calibrator.update()
    return calibrator, resultats


def test_calibration_compte_les_poissons_pas_les_echantillons():
    calme = [(1.0, False)] * AutoCalibrator.PEAK_GAP_SAMPLES
    samples = []
    for poisson in ([5.2, 8.0, 7.0, 5.1], [5.5, 9.0, 5.3]):
        samples += [(level, True) for level in poisson] + calme

    calibrator, resultats = _calibrer(samples)
    assert calibrator.get_peak_count() == 2
    assert resultats == [6.8]  # 85 % du poisson le moins fort (8.0)


@pytest.mark.parametrize('samples', [[], [(0.0, False)] * 20])
def test_calibration_sans_son(samples):
    assert _calibrer(samples)[1] == [None]


# === Delais ===

def _delai_moyen(speed):
    randomizer = HumanLikeRandomizer(HumanProfile('Test', speed, 0.5, 0.0, 1.0, 0.5))
    return statistics.mean(randomizer.get_humanized_delay(0.1, 3.0) for _ in range(800))


def test_profil_rapide_plus_rapide_que_lent():
    assert _delai_moyen(1.5) < _delai_moyen(1.0) < _delai_moyen(0.7)


def test_delais_dans_les_limites():
    randomizer = HumanLikeRandomizer(HumanProfile())
    for boost in (False, True):
        for _ in range(300):
            assert 0.09 <= randomizer.get_humanized_delay(0.1, 1.5, {}, boost) <= 1.65
