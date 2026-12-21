"""Metadata shared by the portable exporter and offline package builders."""

GAME_BUILD = "95039"
BUILD_FILE = "data/global/dataversionbuild.txt"
BUILD_BYTES = GAME_BUILD.encode("ascii")
MODINFO_BYTES = b'{"name":"D2RNav",\r\n"savepath": "../"}'
