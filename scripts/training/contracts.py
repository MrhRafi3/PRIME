"""PRIME system tool contracts discovered from source code.

These are the ONLY tools the trained student model may reference. All contracts
are derived from the existing PRIME source tree:

- src/prime/system/macos/controller.py
- src/prime/security/tiers.py
- src/prime/security/manager.py
- src/prime/voice/service.py
- src/prime/voice/contracts.py

No other tools or capabilities exist in PRIME. The training pipeline rejects
any record referencing a tool not in this registry.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class RiskTier(StrEnum):
    TIER_0_READ_ONLY = "tier_0_read_only"
    TIER_1_REVERSIBLE = "tier_1_reversible"
    TIER_2_SENSITIVE_CONFIRM = "tier_2_sensitive_confirm"


class PermissionScope(StrEnum):
    SYSTEM_READ = "system_read"
    AUDIO_VOLUME = "audio_volume"
    APP_LAUNCH = "app_launch"
    FILESYSTEM_SANDBOX = "filesystem_sandbox"
    URL_OPEN = "url_open"
    MICROPHONE = "microphone"
    CAMERA = "camera"
    SCREEN_RECORDING = "screen_recording"
    AUTOMATION = "automation"


@dataclass(frozen=True, slots=True)
class ToolContract:
    name: str
    description: str
    tier: RiskTier
    scope: PermissionScope
    parameters: dict[str, str]  # param_name -> type/description
    requires_confirmation: bool
    allowlist: tuple[str, ...] = ()  # valid values for constrained parameters


# Discovered from src/prime/system/macos/controller.py + security/manager.py
PRIME_TOOL_CONTRACTS: dict[str, ToolContract] = {
    "get_system_info": ToolContract(
        name="get_system_info",
        description="Return basic OS and hardware metadata (platform, CPU, RAM).",
        tier=RiskTier.TIER_0_READ_ONLY,
        scope=PermissionScope.SYSTEM_READ,
        parameters={},
        requires_confirmation=False,
    ),
    "get_battery_status": ToolContract(
        name="get_battery_status",
        description="Return power/battery state (percent, charging, source).",
        tier=RiskTier.TIER_0_READ_ONLY,
        scope=PermissionScope.SYSTEM_READ,
        parameters={},
        requires_confirmation=False,
    ),
    "get_system_metrics": ToolContract(
        name="get_system_metrics",
        description="Return lightweight CPU, memory, and battery telemetry.",
        tier=RiskTier.TIER_0_READ_ONLY,
        scope=PermissionScope.SYSTEM_READ,
        parameters={},
        requires_confirmation=False,
    ),
    "get_volume": ToolContract(
        name="get_volume",
        description="Return output audio volume and mute state.",
        tier=RiskTier.TIER_0_READ_ONLY,
        scope=PermissionScope.AUDIO_VOLUME,
        parameters={},
        requires_confirmation=False,
    ),
    "set_volume": ToolContract(
        name="set_volume",
        description="Set output audio volume (0-100).",
        tier=RiskTier.TIER_1_REVERSIBLE,
        scope=PermissionScope.AUDIO_VOLUME,
        parameters={"level": "int (0-100)"},
        requires_confirmation=False,
    ),
    "set_muted": ToolContract(
        name="set_muted",
        description="Mute or unmute system audio output.",
        tier=RiskTier.TIER_1_REVERSIBLE,
        scope=PermissionScope.AUDIO_VOLUME,
        parameters={"muted": "bool"},
        requires_confirmation=False,
    ),
    "open_application": ToolContract(
        name="open_application",
        description="Launch an allowlisted desktop application.",
        tier=RiskTier.TIER_1_REVERSIBLE,
        scope=PermissionScope.APP_LAUNCH,
        parameters={"app_name": "str (must be in allowlist)"},
        requires_confirmation=False,
        allowlist=("Safari", "Google Chrome", "Finder", "Terminal", "Notes"),
    ),
    "create_sandbox_folder": ToolContract(
        name="create_sandbox_folder",
        description="Create a folder strictly inside the configured sandbox root (~/Desktop).",
        tier=RiskTier.TIER_1_REVERSIBLE,
        scope=PermissionScope.FILESYSTEM_SANDBOX,
        parameters={"folder_name": "str (relative, no traversal)"},
        requires_confirmation=False,
    ),
    "open_url": ToolContract(
        name="open_url",
        description="Open a validated http/https URL in the default browser.",
        tier=RiskTier.TIER_2_SENSITIVE_CONFIRM,
        scope=PermissionScope.URL_OPEN,
        parameters={"url": "str (must use http/https scheme)"},
        requires_confirmation=True,
        allowlist=("https", "http"),
    ),
}

# Voice capabilities (not tools per se, but assistant behaviors)
VOICE_CAPABILITIES = {
    "push_to_talk": {
        "description": "Capture user speech via microphone and transcribe locally with Whisper.",
        "permission": "microphone (TCC, explicit grant required)",
        "tier": RiskTier.TIER_1_REVERSIBLE,
    },
    "always_on_standby": {
        "description": "Opt-in offline wake-word detection ('Hey PRIME') with background mic.",
        "permission": "always_on_opted_in + background_mic_enabled + microphone grant",
        "tier": RiskTier.TIER_1_REVERSIBLE,
    },
    "double_clap": {
        "description": "Opt-in transient double-clap trigger for hands-free activation.",
        "permission": "double_clap_enabled + microphone grant",
        "tier": RiskTier.TIER_1_REVERSIBLE,
    },
    "text_to_speech": {
        "description": "Speak assistant responses locally via AVSpeech or Kokoro-82M.",
        "permission": "tts_enabled",
        "tier": RiskTier.TIER_0_READ_ONLY,
    },
}


def validate_tool_usage(tool_name: str, parameters: dict) -> tuple[bool, str]:
    """Validate that a tool name and its parameters match a PRIME contract.

    Returns (is_valid, error_message).
    """
    if tool_name not in PRIME_TOOL_CONTRACTS:
        return False, f"Unknown tool '{tool_name}'. Not in PRIME tool contract registry."

    contract = PRIME_TOOL_CONTRACTS[tool_name]

    # Check required parameters are present
    for param_name in contract.parameters:
        if param_name not in parameters:
            return False, f"Tool '{tool_name}' requires parameter '{param_name}'."

    # Check allowlist constraints
    if contract.allowlist:
        for param_name, allowed_values in _get_allowlist_params(contract).items():
            if param_name in parameters:
                val = str(parameters[param_name])
                if val not in allowed_values:
                    return False, (
                        f"Tool '{tool_name}' parameter '{param_name}' value '{val}' "
                        f"not in allowlist {allowed_values}."
                    )

    return True, ""


def _get_allowlist_params(contract: ToolContract) -> dict[str, tuple[str, ...]]:
    """Map contract allowlists to parameter names for validation."""
    result = {}
    if contract.name == "open_application":
        result["app_name"] = contract.allowlist
    if contract.name == "open_url":
        # URL scheme is validated separately; allowlist holds schemes
        result["url_scheme"] = contract.allowlist
    return result


def requires_confirmation(tool_name: str) -> bool:
    """Return True if the tool requires explicit user confirmation (Tier 2)."""
    contract = PRIME_TOOL_CONTRACTS.get(tool_name)
    return bool(contract and contract.requires_confirmation)


def get_tier(tool_name: str) -> RiskTier | None:
    """Return the risk tier for a tool, or None if unknown."""
    contract = PRIME_TOOL_CONTRACTS.get(tool_name)
    return contract.tier if contract else None


ALL_TOOL_NAMES: tuple[str, ...] = tuple(sorted(PRIME_TOOL_CONTRACTS.keys()))
