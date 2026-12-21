# Moodify Team Assignment
# ========================================
# Owner: Member 1
# Branch: member-1-home-themes
# Task: Shell, Home, Dynamic Themes & Settings
# Responsibility: Application entry point and page registration.
# ========================================

"""Moodify entry point: builds the shared services, registers every page in the
shell and connects the modules through the event bus.

    python main.py            real database (music/ is scanned on start), real camera if available
    python main.py --mock     demo mode: sample songs + a fake camera that changes mood
    python main.py --page library      open on another page (key from ui/main_window.py PAGES)

Integration is one line per member (see REAL_PROVIDERS below): when a real class
exists in the member's module and matches the Protocol in shared/mocks.py, it is used
automatically; until then the app falls back to the mock (--mock) or to nothing.
A page that cannot be built shows a placeholder instead of crashing the app.
"""
from __future__ import annotations

import argparse
import importlib
import sys
from dataclasses import dataclass
from typing import Any, Optional

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from config import ASSETS_DIR, load_settings
from ai.recommender import rank_tracks
from shared.event_bus import event_bus
from shared.models import MoodReading, MoodState, PlaybackState
from core.theme_manager import ThemeManager
from core.listening_history import ListeningHistoryTracker
from shared.mocks import (
    AudioAnalyzer, EmotionStream, MockAudioAnalyzer, MockEmotionStream, MockTrackRepository,
)
from ui.main_window import PAGES, MainWindow, build_page

# Where a member's real implementation lives. The first class in `names` that can be
# created and satisfies the Protocol is used. Add your class name here if it differs.
REAL_PROVIDERS = {
    "emotion": ("ai.emotion_detector", ("EmotionDetector", "EmotionStreamImpl", "EmotionWorker")),
    "analyzer": ("core.audio_analyzer", ("LibrosaAnalyzer", "LibrosaAudioAnalyzer",
                                         "AudioFeatureExtractor")),
}


@dataclass
class Services:
    repo: Any = None                      # TrackRepository
    player: Any = None                    # AudioPlayer
    analyzer: Any = None                  # AudioAnalyzer or None
    emotions: Any = None                  # EmotionStream or None


def load_fonts() -> None:
    """Register the bundled fonts (assets/fonts/*.ttf) so the retro typography works."""
    fonts = ASSETS_DIR / "fonts"
    if fonts.is_dir():
        for path in sorted(fonts.glob("*.ttf")):
            QFontDatabase.addApplicationFont(str(path))


def load_real(kind: str, protocol, **options) -> Optional[Any]:
    """Create a member's real provider if it exists and matches `protocol`, else None."""
    module_name, names = REAL_PROVIDERS[kind]
    try:
        module = importlib.import_module(module_name)
    except Exception as error:                        # noqa: BLE001 - module missing/not ready
        print(f"[Moodify] {module_name} not ready: {error!r}")
        return None
    for name in names:
        cls = getattr(module, name, None)
        if cls is None or cls is protocol:
            continue
        for kwargs in (options, {}):                  # try with settings, then plain
            try:
                provider = cls(**kwargs)
            except Exception:                         # noqa: BLE001 - wrong signature etc.
                continue
            if isinstance(provider, protocol):
                return provider
    return None


def create_services(use_mock: bool, settings: dict) -> Services:
    services = Services()
    services.analyzer = load_real("analyzer", AudioAnalyzer)
    services.emotions = load_real("emotion", EmotionStream,
                                  camera_index=settings["camera_index"],
                                  interval_ms=settings["sampling_interval_ms"])
    tracks: list = []
    try:
        if use_mock:
            from core.audio_player import sample_tracks
            tracks = sample_tracks()
            services.repo = MockTrackRepository(tracks)
            services.analyzer = services.analyzer or MockAudioAnalyzer()
            services.emotions = services.emotions or MockEmotionStream(interval_ms=3000)
        else:
            from database.db_manager import DatabaseManager
            from database.metadata_scanner import scan_library
            services.repo = DatabaseManager()
            scan_library(services.repo, analyzer=services.analyzer)
            tracks = services.repo.list_tracks()
    except Exception as error:                        # noqa: BLE001 - keep the app alive
        print(f"[Moodify] library unavailable: {error!r}")
    try:
        from core.audio_player import AudioPlayer
        services.player = AudioPlayer(tracks, crossfade_seconds=settings["crossfade_seconds"])
    except Exception as error:                        # noqa: BLE001
        print(f"[Moodify] audio player unavailable: {error!r}")
    return services


def create_pages(services: Services, theme: ThemeManager) -> dict:
    """Build every page. Each one is isolated: a failure becomes a placeholder."""
    repo, player, analyzer = services.repo, services.player, services.analyzer

    def need(name: str, value):
        if value is None:
            raise RuntimeError(f"{name} is not available")
        return value

    def make(module: str, cls: str, *args, **kwargs):
        return getattr(importlib.import_module(module), cls)(*args, **kwargs)

    titles = {key: full for key, _, full in PAGES}
    builders = {
        "home": lambda: make("ui.home_page", "HomePage", repo),
        "mood": lambda: make("ui.mood_detection_page", "MoodDetectionPage", None, repo, player),
        "now_playing": lambda: make("ui.now_playing_page", "NowPlayingPage",
                                    need("audio player", player), repo),
        "visualizer": lambda: make("ui.visualizer_page", "VisualizerPage",
                                   need("audio player", player), analyzer),
        "recommendations": lambda: make("ui.recommendations_page", "RecommendationsPage",
                                        None, repo, player, theme),
        "library": lambda: make("ui.library_page", "LibraryPage", need("library", repo),
                                player=player, analyzer=analyzer),
        "playlists": lambda: make("ui.playlists_page", "PlaylistsPage", need("library", repo), player=player),
        "themes": lambda: make("ui.themes_page", "ThemesPage", theme),
        "settings": lambda: make("ui.settings_page", "SettingsPage"),
    }
    return {key: build_page(titles[key], factory) for key, factory in builders.items()}


def wire(window: MainWindow, pages: dict, services: Services, theme: ThemeManager) -> None:
    """Connect pages and services. Only signals that really exist are connected."""
    player, repo, emotions = services.player, services.repo, services.emotions

    def connect(key: str, signal_name: str, slot) -> None:
        signal = getattr(pages.get(key), signal_name, None)
        if signal is not None:
            signal.connect(slot)

    def tune_station(mood) -> None:
        """Home station: rank and play the selected mood without navigating away."""
        theme.set_mood(mood)
        event_bus.mood_detected.emit(MoodReading(
            mood=mood, confidence=1.0,
            scores={state: float(state == mood) for state in MoodState},
            source="manual",
        ))
        if repo is None or player is None:
            window.show_message("Music library or audio player is unavailable.")
            return
        candidates = repo.list_tracks(mood)
        is_playable = getattr(player, "is_playable", None)
        if callable(is_playable):
            candidates = [track for track in candidates if is_playable(track)]
        tracks = [result.track for result in rank_tracks(candidates, mood, 1.0)]
        if not tracks:
            window.show_message(f"No playable {mood.value} songs yet. Put files in "
                                f"music/{mood.key}/ and scan the library.")
            return
        player.set_queue(tracks, autoplay=True)

    def rescan() -> None:
        if emotions is not None and hasattr(emotions, "emit_once"):
            emotions.emit_once()                       # mock feed answers immediately
        else:
            window.navigate("mood")                    # real camera page does the scan

    def apply_settings(settings: dict) -> None:
        theme.auto_switch = settings["theme_auto_switch"]
        if player is not None:
            player.set_crossfade_seconds(settings["crossfade_seconds"])

    connect("home", "station_requested", tune_station)
    connect("home", "navigate_requested", window.navigate)
    connect("now_playing", "browse_requested", lambda: window.navigate("library"))
    connect("now_playing", "rescan_requested", rescan)
    connect("visualizer", "back_requested", lambda: window.navigate("now_playing"))
    connect("settings", "settings_changed", apply_settings)

    if player is not None:
        player.error_occurred.connect(window.show_message)

        def follow_playing_track(*_):
            # Theme only: never publish a mood reading or replace the queue.
            if not theme.auto_switch or player.state != PlaybackState.PLAYING:
                return
            track = player.current_track
            mood = getattr(track, "mood", None)
            if isinstance(mood, MoodState):
                theme.set_mood(mood)

        player.track_changed.connect(follow_playing_track)
        player.state_changed.connect(follow_playing_track)
        theme.auto_switch_changed.connect(follow_playing_track)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Moodify - AI-powered music player")
    parser.add_argument("--mock", action="store_true",
                        help="demo mode: sample songs and a fake camera")
    parser.add_argument("--page", default="home", choices=[key for key, *_ in PAGES],
                        help="page to open first")
    args, qt_args = parser.parse_known_args(argv if argv is not None else sys.argv[1:])

    app = QApplication([sys.argv[0], *qt_args])
    app.setApplicationName("Moodify")
    load_fonts()
    settings = load_settings()

    theme = ThemeManager(app)                          # starts on the last used theme
    services = create_services(args.mock, settings)
    history = (ListeningHistoryTracker(services.player, services.repo)
               if services.player is not None and services.repo is not None else None)
    window = MainWindow(theme, player=services.player)
    pages = create_pages(services, theme)
    window.register_standard_pages(pages)
    wire(window, pages, services, theme)

    theme.apply()                                      # installs the style sheet, tells every page
    window.navigate(args.page)
    window.show()
    if services.emotions is not None:
        services.emotions.start()

    def shutdown() -> None:
        if history is not None:
            history.close()
        theme.shutdown()
        if services.emotions is not None:
            services.emotions.stop()
        if services.player is not None:
            services.player.shutdown()
        close = getattr(services.repo, "close", None)
        if close:
            close()

    app.aboutToQuit.connect(shutdown)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())