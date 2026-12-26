"""Desktop interface language. Mod profiles and game strings never pass through here."""
import os
import re
from pathlib import Path

from tools.display import target_messages
from tools.display.editor_messages import ERRORS, MESSAGES

LANGUAGES = {"zh": "简体中文", "en": "English", "ko": "한국어"}
_language = "zh"


def language():
    return _language


def set_language(key):
    global _language
    if key not in LANGUAGES:
        raise ValueError(key)
    _language = key


def preference_file():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "D2RNavBuilder" / "language.txt"


def load_language():
    try:
        key = preference_file().read_text("ascii").strip()
    except (OSError, UnicodeError):
        key = "zh"
    set_language(key if key in LANGUAGES else "zh")


def save_language():
    path = preference_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(language(), encoding="ascii")
    except OSError:
        return False
    return True


def tr(message, **values):
    if _language != "zh":
        pair = MESSAGES.get(message) or target_messages.MESSAGES.get(message)
        if pair:
            message = pair[_language == "ko"]
    return message.format(**values) if values else message


def error_text(exc):
    """Translate known renderer errors at the GUI boundary, retaining technical details."""
    text = str(exc)
    if _language != "zh":
        for pattern, english, korean in (*ERRORS, *target_messages.ERRORS):
            match = re.fullmatch(pattern, text, flags=re.DOTALL)
            if match:
                return (korean if _language == "ko" else english).format(**match.groupdict())
    return tr(text)
