"""PySide6 application lifecycle runner, tray, and single-instance host for PRIME."""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from prime.config.settings import PrimeConfig
from prime.core.app import PrimeApp
from prime.security.tiers import PermissionState
from prime.ui.bridge import PrimeUIBridge
from prime.ui.single_instance import SingleInstanceGuard


def _build_tray_icon() -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#0B1526"))
    painter.setPen(QColor("#38BDF8"))
    painter.drawEllipse(2, 2, 28, 28)
    painter.setBrush(QColor("#22D3EE"))
    painter.drawEllipse(11, 11, 10, 10)
    painter.end()
    return QIcon(pixmap)


def launch_ui(
    config: PrimeConfig,
    *,
    auto_close_ms: int = 0,
    screenshot_path: Path | None = None,
    tray: bool = False,
    standby: bool = False,
    minimized: bool = False,
) -> int:
    """Launch the PRIME Qt Quick/QML desktop UI and manage clean shutdown."""
    qt_app = QApplication.instance()
    owns_qt_app = qt_app is None
    if qt_app is None:
        qt_app = QApplication(sys.argv[:1])

    window_holder: list[object] = []

    def _on_ipc_command(cmd: str) -> None:
        if cmd == "SHOW" and window_holder:
            win = window_holder[0]
            win.show()  # type: ignore[attr-defined]
            win.raise_()  # type: ignore[attr-defined]
            win.requestActivate()  # type: ignore[attr-defined]

    use_single_instance = auto_close_ms == 0 and screenshot_path is None
    guard: SingleInstanceGuard | None = None
    if use_single_instance:
        guard = SingleInstanceGuard(
            config.storage.data_dir,
            server_name=f"{config.identity.bundle_id}.ipc",
            on_command=_on_ipc_command,
        )
        if not guard.acquire_or_notify_existing("SHOW"):
            return 0

    QQuickStyle.setStyle("Basic")
    qt_app.setApplicationName(config.identity.app_name)
    qt_app.setOrganizationName(config.identity.owner)
    qt_app.setApplicationVersion(config.identity.version)
    if tray or config.activation.always_on_opted_in:
        qt_app.setQuitOnLastWindowClosed(False)

    prime_app = PrimeApp(config)
    prime_app.bootstrap()
    bridge = PrimeUIBridge(prime_app)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("primeBridge", bridge)

    qml_path = Path(__file__).resolve().parent / "qml" / "Main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))

    if not engine.rootObjects():
        bridge.shutdown()
        if guard is not None:
            guard.release()
        prime_app.shutdown()
        return 1

    root_window = engine.rootObjects()[0]
    window_holder.append(root_window)

    def _show_window() -> None:
        root_window.show()
        root_window.raise_()
        root_window.requestActivate()

    tray_icon: QSystemTrayIcon | None = None
    if (tray or config.activation.always_on_opted_in) and QSystemTrayIcon.isSystemTrayAvailable():
        tray_icon = QSystemTrayIcon(_build_tray_icon(), qt_app)
        tray_icon.setToolTip("PRIME — Local Voice Assistant")
        menu = QMenu()
        show_act = QAction("Show PRIME HUD", menu)
        show_act.triggered.connect(_show_window)
        mute_act = QAction("Toggle Mic Privacy Mute", menu)
        mute_act.triggered.connect(bridge.togglePrivacyMute)
        quit_act = QAction("Quit PRIME", menu)
        quit_act.triggered.connect(qt_app.quit)
        menu.addAction(show_act)
        menu.addAction(mute_act)
        menu.addSeparator()
        menu.addAction(quit_act)
        tray_icon.setContextMenu(menu)
        tray_icon.show()

    if minimized and tray_icon is not None:
        root_window.hide()

    # Never trigger TCC prompt automatically; start standby ONLY if opted in and already granted
    if (
        (standby or config.activation.always_on_opted_in)
        and config.activation.always_on_opted_in
        and config.activation.background_mic_enabled
        and not config.activation.privacy_muted
        and prime_app.voice.check_mic_permission() == PermissionState.GRANTED
    ):
        with contextlib.suppress(Exception):
            prime_app.start_always_on_standby(allow_prompt=False)

    def _capture_and_maybe_close() -> None:
        if screenshot_path is not None:
            screenshot_path.parent.mkdir(parents=True, exist_ok=True)
            image = root_window.grabWindow()
            image.save(str(screenshot_path), "PNG")
        if auto_close_ms > 0:
            qt_app.quit()

    if screenshot_path is not None:
        delay = max(400, auto_close_ms - 150) if auto_close_ms > 0 else 800
        QTimer.singleShot(delay, _capture_and_maybe_close)
    elif auto_close_ms > 0:
        QTimer.singleShot(auto_close_ms, qt_app.quit)

    exit_code = 0
    try:
        if owns_qt_app:
            exit_code = qt_app.exec()
    finally:
        if tray_icon is not None:
            tray_icon.hide()
        for obj in engine.rootObjects():
            obj.close()
        qt_app.processEvents()
        del engine
        bridge.shutdown()
        if guard is not None:
            guard.release()
        prime_app.shutdown()

    return int(exit_code)
