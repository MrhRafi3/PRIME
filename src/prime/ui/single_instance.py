"""Single-instance lock and local IPC forwarder preventing duplicate PRIME launches."""

from __future__ import annotations

import hashlib
import os
import tempfile
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject
from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstanceGuard(QObject):
    """Coordinates single active UI/standby instance via QLockFile and QLocalServer."""

    def __init__(
        self,
        data_dir: Path,
        server_name: str = "com.mrhrafi3.prime.ipc",
        *,
        on_command: Callable[[str], None] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._data_dir = data_dir
        self._lock_path = data_dir / "prime.lock"
        # macOS Unix domain sockets have a 104-byte sun_path limit; use a short hashed socket path.
        digest = hashlib.sha256(f"{data_dir.resolve()}::{server_name}".encode()).hexdigest()[:16]
        self._socket_path = Path(tempfile.gettempdir()) / f"prime_{digest}.sock"
        self._on_command = on_command
        self._lock_file: QLockFile | None = None
        self._server: QLocalServer | None = None
        self._is_primary = False

    @property
    def is_primary(self) -> bool:
        return self._is_primary

    def acquire_or_notify_existing(self, command: str = "SHOW") -> bool:
        """Acquire primary lock or signal existing running instance and return False."""
        self._data_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self._data_dir, 0o700)

        lock = QLockFile(str(self._lock_path))
        lock.setStaleLockTime(0)
        if not lock.tryLock(50):
            self._notify_existing(command)
            return False

        self._lock_file = lock
        self._is_primary = True
        self._start_server()
        return True

    def _start_server(self) -> None:
        socket_str = str(self._socket_path)
        QLocalServer.removeServer(socket_str)
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if server.listen(socket_str):
            if self._socket_path.exists():
                os.chmod(self._socket_path, 0o600)
            server.newConnection.connect(self._handle_new_connection)
            self._server = server

    def _handle_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            client = self._server.nextPendingConnection()
            if client is None:
                continue
            if client.waitForReadyRead(250):
                payload = bytes(client.readAll()).decode("utf-8", errors="ignore").strip()
                if payload and self._on_command is not None:
                    self._on_command(payload)
            client.disconnectFromServer()
            client.deleteLater()

    def _notify_existing(self, command: str) -> bool:
        sock = QLocalSocket()
        sock.connectToServer(str(self._socket_path))
        if not sock.waitForConnected(400):
            return False
        sock.write(command.encode("utf-8"))
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True

    def release(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
            QLocalServer.removeServer(str(self._socket_path))
        if self._lock_file is not None:
            if self._lock_file.isLocked():
                self._lock_file.unlock()
            self._lock_file = None
        self._is_primary = False
