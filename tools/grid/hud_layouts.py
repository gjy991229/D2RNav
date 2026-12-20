"""Build the shared, non-interactive navigation panel for both HD input layouts."""

import json

from .hud import original


def launcher(raw):
    # Controller/HUDPanelHD inherits the base fields, but supplies its own child
    # list. Use the same name on both so overriding a child never adds a second
    # panel. Leave the stock HUD itself at its original priority and anchor.
    text = raw.decode("utf-8-sig")
    if text.count('"name": "HUDPanel"') != 1 or "NavWatchFullLayer" in text:
        raise ValueError("Expected a stock HUDPanelHD layout")
    widget = {
        "type": "TimerWidget",
        "name": "NavWatchFullLayer",
        "fields": {"time": -1, "message": "PanelManager:OpenPanel:D2RNavOverlay"},
    }
    end = text.rindex("]")
    children = text[:end].rstrip().rstrip(",")
    return children + ",\n        " + json.dumps(widget) + "\n    " + text[end:]


def bundle_hud(archive):
    for name, prefix in (("hud.json", ""), ("hud-controller.json", "controller/")):
        src = original("global/ui/layouts/" + prefix + "hudpanelhd.json")
        archive.writestr(name, launcher(src))
    # Automap is -110. The first HUD panels are -100. Use a separate root,
    # since the stock HUDPanel is +100 on mouse and -3 on controller. The
    # sprite is 6144 x 2160 design units and its shader uses the centre as UV .5.
    panel = {
        "type": "TooltipsPanel",
        "name": "D2RNavOverlay",
        "fields": {"priority": -109, "anchor": {"x": 0.5, "y": 0.5}},
        "children": [
            {
                "type": "ImageWidget",
                "name": "NavWatchImage",
                "fields": {
                    "filename": "PANEL/HUD_02/navwatch_full",
                    "rect": {"x": -3072, "y": -1080},
                },
            }
        ],
    }
    archive.writestr("hud-overlay.json", json.dumps(panel))
