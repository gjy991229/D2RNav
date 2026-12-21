"""Shared navigation IDs and names for release builds and the display builder."""
import json
from pathlib import Path
import unicodedata


CONFIG = Path(__file__).resolve().parents[3] / "config"
DEFAULT_LOCALE = "sgCN"
WAYPOINT = 167
# Standard packages hide these navigation targets. Quest directions for
# the Summoner, Nihlathak and Radament stay enabled.
NAMED_BOSSES = (141, 142, 143, 145, 166)
LABELS = 173
RESERVED = {0, 146, 147, 148, 149}


def omitted_words(hidden):
    """Six uints indexed by navigation ID in the Pixel UI's skipID()."""
    words = [0] * 6
    for target in hidden:
        words[target // 32] |= 1 << (target % 32)
    return ",".join(f"{word}u" for word in words)


def read_table(path):
    def entries(items):
        result = {}
        for key, value in items:
            if not key.isascii() or not key.isdecimal() or str(int(key)) != key or int(key) in result:
                raise ValueError(f"{path}: invalid or duplicate ID {key!r}")
            result[int(key)] = value
        return result

    data = json.loads(path.read_bytes(), object_pairs_hook=entries)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected an ID mapping")
    return data


def _names(files, limit, glyphs):
    names = [""] * LABELS
    for path in files:
        for key, value in read_table(path).items():
            if key in RESERVED or key >= LABELS or not isinstance(value, str) or not (
                    value.strip() == value and 1 <= len(value) <= limit and value.isprintable()
                    and not any(unicodedata.category(c).startswith("M") for c in value)):
                raise ValueError(f"{path}: invalid label {key} = {value!r}")
            names[key] = value
    if len(set("".join(names))) > glyphs:
        raise ValueError(f"Navigation font supports at most {glyphs} unique characters")
    return names


def labels(locale=None, config=CONFIG):
    """Partial translations inherit the same Songgang names as the release."""
    files = [config / "locales" / f"{DEFAULT_LOCALE}.json"]
    if locale is not None:
        files.append(Path(locale))
    return _names(files, 40, 320)


def compact_labels(config=CONFIG):
    """Opt-in short captions for the builder and the original four-cell renderer."""
    return _names([config / "locales/zhCN.json"], 4, 256)
