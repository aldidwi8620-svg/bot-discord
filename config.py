import os
from dotenv import load_dotenv

load_dotenv()


def _get_int(key: str, default: int = 0) -> int:
    value = os.getenv(key, "").strip()
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _get_int_list(key: str) -> list[int]:
    raw = os.getenv(key, "").strip()
    if not raw:
        return []
    result: list[int] = []
    for item in raw.split(","):
        item = item.strip()
        if item.isdigit():
            result.append(int(item))
    return result


DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "").strip()
COMMAND_PREFIX: str = os.getenv("COMMAND_PREFIX", "!").strip() or "!"

# Voice Channel & Auto-Moderation
TEMP_VC_CATEGORY_ID: int = _get_int("TEMP_VC_CATEGORY_ID")
AFK_CHANNEL_ID: int = _get_int("AFK_CHANNEL_ID")
MUTE_MOVE_DELAY: int = _get_int("MUTE_MOVE_DELAY", 120)

VC_SPAM_THRESHOLD: int = _get_int("VC_SPAM_THRESHOLD", 4)
VC_SPAM_RESET_SECONDS: int = _get_int("VC_SPAM_RESET_SECONDS", 120)
VC_SPAM_TIMEOUT_SECONDS: int = _get_int("VC_SPAM_TIMEOUT_SECONDS", 120)

# Logging Channels
WARNING_LOG_CHANNEL_ID: int = _get_int("WARNING_LOG_CHANNEL_ID")
VOICE_LOG_CHANNEL_ID: int = _get_int("VOICE_LOG_CHANNEL_ID")
USERINFO_LOG_CHANNEL_ID: int = _get_int("USERINFO_LOG_CHANNEL_ID")
LOCKDOWN_LOG_CHANNEL_ID: int = _get_int("LOCKDOWN_LOG_CHANNEL_ID")

# Channel/Category IDs excluded from /server unlock
UNLOCK_EXCLUSION_IDS: set[int] = set(_get_int_list("UNLOCK_EXCLUSION_IDS"))
