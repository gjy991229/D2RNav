"""Fast display option, dependency and generated source checks without packaging."""
import json
import random
from itertools import product
import unittest
from functools import lru_cache
from unittest.mock import patch

from tools.bin_full.compute import portable
from zipfile import ZipFile

from tools.display import advanced, grid_preview, navwatch as nw, pixel_editor
from tools.pixel import profiles


class Options(unittest.TestCase):
    def test_preview_affix_scale(self):
        from PIL import ImageChops

        profile = nw.editor_defaults() | dict(navigation=False)
        for w, h in ((960, 540), (1024, 576), (1600, 900), (1920, 1080)):
            for home in nw.SIDES:
                with self.subTest(size=(w, h), home=home):
                    blank = grid_preview.render(profile | dict(lineAlpha=0), w, h, home=home)
                    pitch = h / 1080 * (1 if home == "center" else .5)
                    # Six 24-unit symbols, four half-width separators and the plate.
                    widths = []
                    for scale in (60, 80, 100):
                        img = grid_preview.render(profile | dict(lineScale=scale), w, h, home=home)
                        box = ImageChops.difference(img, blank).getbbox()
                        self.assertIsNotNone(box)
                        widths.append(box[2] - box[0])
                        self.assertAlmostEqual(widths[-1], 200 * pitch * .8 * scale/100, delta=3)
                    self.assertLess(widths[0], widths[1])
                    self.assertLess(widths[1], widths[2])

    def test_round_trip_and_bounds(self):
        keys = [row[0] for group in advanced.GROUPS.values() for row in group]
        self.assertEqual(len(set(keys)), len(keys))
        for k in keys:
            value = nw.DEFAULT[k]
            if k in advanced.RANGES:
                lo, hi = advanced.RANGES[k]
                valid, invalid = (lo, hi), (lo-1, hi+1, True)
            elif k in advanced.CHOICES:
                valid, invalid = advanced.CHOICES[k], ["unknown"]
            elif type(value) is bool:
                valid, invalid = (False, True), (1, "false")
            else:
                valid, invalid = ["#AA22BB"], ["#GGGGGG"]
            for v in valid:
                self.assertEqual(nw.settings(json.loads(json.dumps({k:v})))[k], v)
            for v in invalid:
                with self.assertRaises(ValueError, msg=k):
                    nw.settings({k:v})

    def test_area_filter(self):
        self.assertEqual(advanced.parse_areas("6，40,75-80,76"), [6,40,75,76,77,78,79,80])
        self.assertEqual(advanced.parse_areas(" "), [])
        for token in ("0", "1-137", "8-4", "2,", "-1", "2-"):
            with self.assertRaises(ValueError):
                advanced.parse_areas(token)
        self.assertEqual(advanced.hidden_areas(nw.settings(dict(act4=False, hiddenAreas=[6]))),
                         {6,103,104,105,106,107,108})
        for items in ([True], [137], [0], [1.0]):
            with self.assertRaises(ValueError):
                nw.settings(dict(hiddenAreas=items))

    def test_categories_preserve_manual_overrides(self):
        profile = nw.settings(dict(questTargets=False, waypoints=False, hidden=[81]))
        hidden = nw.effective(profile)["hidden"]
        self.assertTrue({20,81,154,155,157,167}.issubset(hidden))
        self.assertTrue(set(nw.NAMED_BOSSES).isdisjoint(hidden))
        self.assertEqual(profile["hidden"], [81])

    def test_layout_filters(self):
        no_map = dict(navCenter=False, navLeft=False, navRight=False)
        for mode in nw.MODES:
            self.assertEqual(nw.effective(nw.settings(no_map | dict(mode=mode)))["navigation"], mode!="Map")
        self.assertFalse(nw.effective(nw.settings(dict(arrowAlpha=0,diamondAlpha=0,labels=False)))["navigation"])
        self.assertFalse(nw.effective(nw.settings(dict(hiddenAreas=list(range(1,137)))))["navigation"])

    def test_palette(self):
        rows = [0xff111111] * (24*17*4)
        edited = advanced.palette(rows.copy(), nw.settings(dict(fireColor="#112233")))
        self.assertEqual(edited[3*96+3], 0xff332211)
        self.assertEqual(edited[10*96+3], 0xff332211)
        self.assertEqual(sum(a!=b for a,b in zip(rows,edited)), 48)


@unittest.skipUnless((nw.ASSETS/"render.zip").exists(), "Build renderer templates first")
class Templates(unittest.TestCase):
    def test_file_consumers(self):
        no_map = dict(mobLeft=False,mobRight=False,mobCenter=False)
        self.assertEqual(nw.planned_files(no_map), nw.planned_files(dict(monsters=False)))
        self.assertEqual(nw.planned_files(dict(act1=False,act2=False,act3=False,act4=False,act5=False)),
                         nw.planned_files(dict(navigation=False)))

    def test_all_modes(self):
        with ZipFile(nw.ASSETS/"render.zip") as archive:
            def read(key):
                return archive.read(key).decode()
            for mode in nw.MODES:
                s = nw.effective(nw.settings(dict(mode=mode, hiddenAreas=[6], columns=4,
                    arrowShape="triangle", markerShape="cross", outline=True, shadow=True,
                    lineScale=80, separateScale=True, monsterScale=85, mobLeft=False,
                    eliteDots=True, separateElite=True, eliteDotSize=80, navRight=False)))
                atlas, widths, hd = nw.font_data(s)
                runs = nw.sprite(archive, atlas, None, hd, b"", navigation=False)
                code = pixel_editor.specialize(nw, profiles.source("zhCN", mode)[0], s)
                for anchor in ("hiddenAreas[5]", "captionInk(", "MONSTER_LOCAL", "if((count|special)", "1.2500000"):
                    self.assertIn(anchor, code, mode)
                if mode in ("Head", "Feet"):
                    self.assertIn("uint4 slots", code)
                    self.assertIn("float glyph=0.;", code)

    def test_each_setting_reaches_a_consumer(self):
        """Vary one field under its enabling switches. Ignore the profile itself."""
        contexts = {
            "mode": {}, "monsterScale": dict(separateScale=True),
            "separateScale": dict(monsterScale=84), "arrowSize": dict(separateArrow=True),
            "separateArrow": dict(arrowSize=75), "separateElite": dict(eliteDots=True,eliteDotSize=116),
            "eliteDotSize": dict(eliteDots=True,separateElite=True),
            "bossNavColor": dict(bossNavTint=True), "estimateColor": dict(estimateTint=True),
            "arrowColor": dict(arrowTint=True), "diamondColor": dict(diamondTint=True),
            "effectColor": dict(shadow=True), "familyColor": dict(familyTint=True),
            "frameColor": dict(frameTint=True),
        }
        for key in ("offsetX","offsetY","rowGap","colGap","columns","autoWidth","panelScale","diamondRadius"):
            contexts[key] = dict(mode="Head")
        for side in advanced.SIDES:
            contexts["nav"+side] = dict(mode="Map")
        for kind in ("dot","crown","boss"):
            contexts[kind+"Color"] = {kind+"Tint": True}
        changed = dict(mode="Feet",language="enUS",navLocale="compact",font="yahei-bold",
                       hidden=[81],hiddenAreas=[40],renames={"81":"WP"},
                       labelsByLocale={"sgCN":{"81":"WP"}},targetColors={"81":"#44CC00"},
                       monsterLabels={"zhCN":{"1":"暗影"}},hiddenMonsterNames=[2],
                       monsterLabelColors={"1":"#114466"},monsterLabelFrames={"1":False},
                       signalColors={"affixMask.2":"#112233"})
        for key, choices in advanced.CHOICES.items():
            changed[key] = next(v for v in choices if v != nw.DEFAULT[key])

        @lru_cache(maxsize=16)
        def font(fields):
            return nw.font_data(nw.settings(json.loads(fields)))

        with ZipFile(nw.ASSETS/"render.zip") as archive:
            @lru_cache(maxsize=None)
            def read(key):
                return archive.read(key).decode()

            def inputs(options):
                s = nw.effective(nw.settings(options))
                fields = {k:s[k] for k in ("mode","font","fontSize","language","renames","navLocale")}
                atlas,widths,hd = font(json.dumps(fields if s["navigation"] and s["labels"] else {}))
                runs = nw.sprite(archive,atlas,None,hd,b"",navigation=False)
                ui = pixel_editor.specialize(nw, profiles.source(s["language"], s["mode"])[0], s)
                layout = json.loads(archive.read("pixel/" + s["language"] + "/layout.json"))
                artwork = pixel_editor.marker_data(nw, s, archive, layout)
                sources,files = nw.file_plan(s,archive)
                return ui,artwork,sources,files,atlas,hd

            for key, value in nw.DEFAULT.items():
                with self.subTest(key=key):
                    before = contexts.get(key,{})
                    if key in changed:
                        new = changed[key]
                    elif type(value) is bool:
                        new = not value
                    elif key in nw.RANGES:
                        low,high = nw.RANGES[key]
                        new = low if low != value else high
                    elif key in nw.FILTERS:
                        new = 1
                    elif key.endswith("Color"):
                        new = "#134579"
                    else:
                        self.fail("Missing probe for " + key)
                    after = before | {key:new}
                    if key in ("rangeX","rangeY","bottom"):
                        # Capture the actual specialized BIN assembly without writing an output.
                        with patch.object(portable,"assemble",side_effect=lambda blob,source,*args: source):
                            def layout(profile):
                                return nw.compile_bin(archive,nw.settings(profile),font("{}")[1],None,nw.ASSETS)
                            self.assertTrue(layout(before)!=layout(after),key)
                    else:
                        self.assertTrue(inputs(before)!=inputs(after),key)

    def test_crossed_render_options(self):
        """Generate source, including mutually disabled layers, without invoking FXC."""
        rng = random.Random(20449)
        count = 0
        with ZipFile(nw.ASSETS/"render.zip") as archive:
            @lru_cache(maxsize=None)
            def read(key):
                return archive.read(key).decode()
            for mode in nw.MODES:
                atlas, widths, hd = nw.font_data(nw.DEFAULT | {"mode":mode})
                runs = nw.sprite(archive,atlas,None,hd,b"",navigation=False)
                program = profiles.source("zhCN",mode)[0]
                columns = range(1,5) if mode in ("Feet","Head") else [2]
                shapes = [advanced.CHOICES[k] for k in ("corners","arrowShape","markerShape")]
                cases = product(*([(False,True)]*4), *shapes, columns)
                for labels,arrows,outline,shadow,corner,arrow,mark,cols in cases:
                    s = {k:rng.choice((False,True)) if type(v) is bool else v for k,v in nw.DEFAULT.items()}
                    s.update({k:rng.choice(lim) for k,lim in nw.RANGES.items()})
                    s.update(mode=mode, labels=labels, arrows=arrows, outline=outline, shadow=shadow,
                             corners=corner, arrowShape=arrow, markerShape=mark, columns=cols,
                             estimate=rng.choice(("solid","hollow")), monsters=True, mobLeft=True,
                             dots=True, navigation=True, navCenter=True, act1=True, ordinaryTargets=True,
                             arrowAlpha=56, labelAlpha=73, hiddenAreas=[6], plateColor="#567711",
                             targetColors={"81":"#EE2244"}, signalColors={"affixMask.4":"#CC3344"})
                    state = nw.effective(s)
                    code = pixel_editor.specialize(nw,program,state)
                    self.assertEqual(code.count("#if"),code.count("#endif"))
                    self.assertEqual(state["navigation"],labels or arrows)
                    self.assertEqual("float4 captionInk(" in code, labels and (outline or shadow))
                    count += 1
        self.assertEqual(count,4320)
