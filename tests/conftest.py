"""
Outils communs aux tests.

Les modules propres a Windows (pywin32, pycaw, comtypes, pynput) sont toujours
remplaces par des faux: les tests tournent sur n'importe quel systeme et
n'envoient jamais un vrai clic ni une vraie touche.
"""

import enum
import os
import sys
import types

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class FakeWindows:
    """Faux bureau Windows: fenetres, processus et messages envoyes."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.windows = {}       # hwnd -> pid
        self.foreground = 0
        self.rect = (0, 0, 800, 600)
        self.messages = []      # (hwnd, message)

    def post_message(self, hwnd, message, wparam, lparam):
        self.messages.append((hwnd, message))

    def enum_windows(self, callback, extra):
        for hwnd in self.windows:
            callback(hwnd, extra)

    @property
    def clicks(self):
        """Nombre de clics droits complets recus."""
        return sum(1 for _, message in self.messages if message == 'UP')


class FakeSession:
    """Fausse session audio pycaw."""

    def __init__(self, name, peak=0.0, pid=1):
        self.peak = peak
        self.ProcessId = pid
        self.queries = 0
        self.Process = types.SimpleNamespace(name=lambda: name, pid=pid)
        self._ctl = types.SimpleNamespace(QueryInterface=self._query)

    def _query(self, interface):
        self.queries += 1
        return types.SimpleNamespace(GetPeakValue=lambda: self.peak)


class FakeAudio:
    """Fausses sessions audio du systeme."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.sessions = []
        self.error = None
        self.calls = 0

    def get_all_sessions(self):
        self.calls += 1
        if self.error:
            raise self.error
        return list(self.sessions)


WINDOWS = FakeWindows()
AUDIO = FakeAudio()


class FakeKey(enum.Enum):
    """Touches speciales de pynput."""
    f8 = 'f8'
    f9 = 'f9'
    f10 = 'f10'
    f11 = 'f11'
    esc = 'esc'
    enter = 'enter'


class FakeKeyCode:
    """Touche avec caractere de pynput."""

    def __init__(self, char):
        self.char = char


class FakeListener:
    """Faux listener clavier: ne lit jamais le vrai clavier."""

    def __init__(self, on_press=None, on_release=None):
        self.on_press = on_press
        self.on_release = on_release

    def start(self):
        pass

    def stop(self):
        pass


def _module(name, **attributes):
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    sys.modules[name] = module
    return module


_module(
    'win32gui',
    PostMessage=WINDOWS.post_message,
    GetClientRect=lambda hwnd: WINDOWS.rect,
    GetForegroundWindow=lambda: WINDOWS.foreground,
    IsWindowVisible=lambda hwnd: True,
    IsWindowEnabled=lambda hwnd: True,
    IsIconic=lambda hwnd: False,
    ShowWindow=lambda hwnd, mode: None,
    SetForegroundWindow=lambda hwnd: None,
    EnumWindows=WINDOWS.enum_windows,
)
_module('win32con', WM_RBUTTONDOWN='DOWN', WM_RBUTTONUP='UP', MK_RBUTTON=2, SW_RESTORE=9)
_module('win32api', MAKELONG=lambda low, high: (high << 16) | low)
_module(
    'win32process',
    GetWindowThreadProcessId=lambda hwnd: (0, WINDOWS.windows.get(hwnd, 0)),
)
_module('comtypes', CLSCTX_ALL=23, CoInitialize=lambda: None, CoUninitialize=lambda: None)
_pycaw = _module('pycaw')
_pycaw.pycaw = _module(
    'pycaw.pycaw',
    AudioUtilities=types.SimpleNamespace(GetAllSessions=AUDIO.get_all_sessions),
    IAudioMeterInformation=object(),
)
_keyboard = _module('pynput.keyboard', Key=FakeKey, KeyCode=FakeKeyCode, Listener=FakeListener)
_module('pynput', keyboard=_keyboard)


@pytest.fixture(autouse=True)
def fichiers_temporaires(tmp_path, monkeypatch):
    """La configuration et les statistiques de l'utilisateur ne sont jamais touchees."""
    from src import config_manager
    monkeypatch.setattr(config_manager, 'CONFIG_FILE', str(tmp_path / 'config.json'))
    monkeypatch.setattr(config_manager, 'STATS_FILE', str(tmp_path / 'stats.json'))
    return tmp_path


@pytest.fixture
def windows():
    """Faux bureau Windows remis a zero."""
    WINDOWS.reset()
    yield WINDOWS
    WINDOWS.reset()


@pytest.fixture
def audio():
    """Fausses sessions audio remises a zero."""
    AUDIO.reset()
    yield AUDIO
    AUDIO.reset()
