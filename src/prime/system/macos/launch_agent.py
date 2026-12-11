"""User-session macOS LaunchAgent manager for approved PRIME login startup."""

from __future__ import annotations

import logging
import os
import plistlib
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from prime import BUNDLE_ID
from prime.logging.logger import get_logger, log_event
from prime.security.policy import ActionDeniedError, ConfirmationRequiredError
from prime.security.tiers import ActionRequest, ConfirmationHandler, PermissionScope, RiskTier

CommandRunner = Callable[[Sequence[str], float], subprocess.CompletedProcess[str]]
_PID_RE = re.compile(r"\bpid\s*=\s*(\d+)")
_STATE_RE = re.compile(r"\bstate\s*=\s*([a-zA-Z0-9_-]+)")


def _default_runner(args: Sequence[str], timeout: float) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(args),
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
        check=False,
    )


@dataclass(frozen=True, slots=True)
class LaunchAgentStatus:
    installed: bool
    loaded: bool
    running: bool
    pid: int | None
    plist_path: Path
    state_label: str = "not_installed"


class LaunchAgentManager:
    """Manages an unprivileged user Aqua-session LaunchAgent cleanly & reversibly."""

    def __init__(
        self,
        *,
        label: str = BUNDLE_ID,
        plist_path: Path | None = None,
        log_dir: Path | None = None,
        python_executable: Path | None = None,
        runner: CommandRunner | None = None,
        uid: int | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._label = label
        self._plist_path = plist_path or (
            Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
        )
        self._log_dir = log_dir or (Path.home() / "Library" / "Logs" / "PRIME")
        self._python_exe = python_executable or Path(sys.executable)
        self._runner = runner or _default_runner
        self._uid = os.getuid() if uid is None else int(uid)
        self._logger = logger or get_logger("prime.system.launch_agent")

    @property
    def label(self) -> str:
        return self._label

    @property
    def plist_path(self) -> Path:
        return self._plist_path

    @property
    def domain_target(self) -> str:
        return f"gui/{self._uid}"

    @property
    def service_target(self) -> str:
        return f"gui/{self._uid}/{self._label}"

    def build_plist_dict(self, *, extra_args: Sequence[str] = ("--tray", "--standby")) -> dict:
        """Build user-session Aqua plist dictionary with crash-only KeepAlive."""
        args = [str(self._python_exe), "-m", "prime", "ui", *extra_args]
        return {
            "Label": self._label,
            "ProgramArguments": args,
            "LimitLoadToSessionType": "Aqua",
            "ProcessType": "Interactive",
            "RunAtLoad": True,
            "KeepAlive": {"SuccessfulExit": False},
            "ThrottleInterval": 10,
            "WorkingDirectory": str(Path.home()),
            "StandardOutPath": str(self._log_dir / "launchd_stdout.log"),
            "StandardErrorPath": str(self._log_dir / "launchd_stderr.log"),
        }

    def render_plist_bytes(self, *, extra_args: Sequence[str] = ("--tray", "--standby")) -> bytes:
        return plistlib.dumps(self.build_plist_dict(extra_args=extra_args), fmt=plistlib.FMT_XML)

    def validate_plist_file(self, path: Path | None = None) -> tuple[bool, str]:
        target = path or self._plist_path
        if not target.is_file():
            return (False, "Plist file does not exist.")
        proc = self._runner(["/usr/bin/plutil", "-lint", str(target)], 5.0)
        out = (proc.stdout or proc.stderr or "").strip()
        return (proc.returncode == 0, out)

    def status(self) -> LaunchAgentStatus:
        installed = self._plist_path.is_file()
        proc = self._runner(["/bin/launchctl", "print", self.service_target], 5.0)
        if proc.returncode != 0:
            return LaunchAgentStatus(
                installed=installed,
                loaded=False,
                running=False,
                pid=None,
                plist_path=self._plist_path,
                state_label="installed_unloaded" if installed else "not_installed",
            )
        output = proc.stdout or ""
        pid_match = _PID_RE.search(output)
        state_match = _STATE_RE.search(output)
        pid = int(pid_match.group(1)) if pid_match else None
        state_label = state_match.group(1).lower() if state_match else "loaded"
        return LaunchAgentStatus(
            installed=installed,
            loaded=True,
            running=(state_label == "running") or (pid is not None and pid > 0),
            pid=pid,
            plist_path=self._plist_path,
            state_label=state_label,
        )

    def install_and_bootstrap(
        self,
        *,
        user_approved: bool = False,
        confirmation_handler: ConfirmationHandler | None = None,
        bootstrap_now: bool = True,
    ) -> LaunchAgentStatus:
        """Write user LaunchAgent plist and register it ONLY after explicit approval."""
        req = ActionRequest(
            action_name="enable_login_launch_agent",
            tier=RiskTier.TIER_2_SENSITIVE_CONFIRM,
            scope=PermissionScope.SYSTEM_READ,
            target=str(self._plist_path),
            reason="Register PRIME user-session LaunchAgent for automatic login startup.",
        )
        if not user_approved:
            if confirmation_handler is None:
                raise ConfirmationRequiredError(
                    "Registering PRIME macOS LaunchAgent requires explicit user approval."
                )
            if not confirmation_handler.request_confirmation(req):
                raise ActionDeniedError("User denied enabling PRIME LaunchAgent.")

        self._plist_path.parent.mkdir(parents=True, exist_ok=True)
        self._log_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self._log_dir, 0o700)

        payload = self.render_plist_bytes()
        tmp = self._plist_path.with_suffix(".plist.tmp")
        tmp.write_bytes(payload)
        os.chmod(tmp, 0o644)
        tmp.replace(self._plist_path)

        valid, lint_msg = self.validate_plist_file(self._plist_path)
        if not valid:
            self._plist_path.unlink(missing_ok=True)
            raise RuntimeError(f"Generated LaunchAgent plist failed plutil validation: {lint_msg}")

        if bootstrap_now:
            # Ensure clean idempotent re-bootstrap if previously loaded
            self._runner(["/bin/launchctl", "bootout", self.service_target], 5.0)
            res = self._runner(
                ["/bin/launchctl", "bootstrap", self.domain_target, str(self._plist_path)],
                8.0,
            )
            if res.returncode != 0:
                err = (res.stderr or res.stdout or "").strip()
                raise RuntimeError(f"launchctl bootstrap failed: {err}")

        log_event(
            self._logger,
            logging.INFO,
            "system.launch_agent_installed",
            "User-session PRIME LaunchAgent configured",
            context={"plist": str(self._plist_path), "bootstrapped": bootstrap_now},
        )
        return self.status()

    def disable_and_uninstall(self) -> LaunchAgentStatus:
        """Boot out LaunchAgent from user GUI session and remove its plist cleanly."""
        self._runner(["/bin/launchctl", "bootout", self.service_target], 5.0)
        if self._plist_path.exists():
            self._runner(
                ["/bin/launchctl", "bootout", self.domain_target, str(self._plist_path)],
                5.0,
            )
            self._plist_path.unlink(missing_ok=True)
        log_event(
            self._logger,
            logging.INFO,
            "system.launch_agent_removed",
            "User-session PRIME LaunchAgent disabled and removed",
            context={"plist": str(self._plist_path)},
        )
        return self.status()
