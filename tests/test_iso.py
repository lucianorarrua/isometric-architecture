import copy, importlib.util, json, pathlib, re, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/isometric-architecture"
loader = importlib.util.spec_from_file_location("iso", SKILL / "scripts/iso.py")
iso = importlib.util.module_from_spec(loader)
loader.loader.exec_module(iso)

BASE = {
    "title": "Test", "lang": "en",
    "zones": [{"id": "net", "style": "network", "rect": [-1, -1, 12, 6], "label": "Net"}],
    "pieces": [
        {"id": "a", "name": "A", "category": "compute", "icon": "glyph:server", "at": [0, 0], "zone": "net"},
        {"id": "b", "name": "B", "category": "database", "shape": "cylinder", "icon": "glyph:database", "at": [6, 0], "zone": "net"},
    ],
    "edges": [{"from": "a", "to": "b"}],
    "flows": [{"name": "F", "title": "Flow", "steps": [{"text": "One", "edges": ["a-b"]}]}],
}


class SpecTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def load(self, change=lambda d: None):
        d = copy.deepcopy(BASE)
        change(d)
        f = self.dir / "spec.json"
        f.write_text(json.dumps(d), encoding="utf-8")
        return iso.Spec(f)

    def assertError(self, change, text):
        self.assertIn(text, "\n".join(self.load(change).errors))

    def assertWarning(self, change, text):
        s = self.load(change)
        self.assertEqual(s.errors, [])
        self.assertIn(text, "\n".join(s.warnings))

    def test_valid_spec_is_clean(self):
        s = self.load()
        self.assertEqual((s.errors, s.warnings), ([], []))

    def test_rejects_broken_references(self):
        self.assertError(lambda d: d["edges"][0].update(to="nope"), "not a piece or a zone")
        self.assertError(lambda d: d["flows"][0]["steps"][0].update(edges=["nope"]), "unknown edge")
        self.assertError(lambda d: d["pieces"][1].update(id="a"), "used twice")
        self.assertError(lambda d: d["pieces"][0].pop("at"), "missing 'at'")
        self.assertError(lambda d: d["pieces"][0].update(colour="red"), "unknown field")

    def test_rejects_impossible_layouts(self):
        self.assertError(lambda d: d["pieces"][1].update(at=[1, 0]), "overlap")
        self.assertError(lambda d: d["pieces"][1].update(at=[20, 0]), "not inside its zone")

    def test_warns_about_what_a_reader_would_notice(self):
        def add(at):
            return lambda d: d["pieces"].append({"id": "c", "name": "C", "category": "compute", "icon": "glyph:app", "at": at})
        self.assertWarning(add([3, 0]), "runs under piece 'c'")
        self.assertWarning(add([3, 3]), "has no edge and is in no flow")
        self.assertWarning(lambda d: d["zones"][0].update(label="A label far too long for a zone this narrow"), "widen the zone")

    def test_large_diagrams_warn_but_build(self):
        def change(d):
            d["zones"], d["flows"] = [], []
            d["pieces"] = [{"id": f"p{k}", "name": f"P{k}", "category": "compute", "icon": "glyph:app", "at": [k % 10 * 4, k // 10 * 4]} for k in range(100)]
            d["edges"] = [{"from": f"p{k}", "to": f"p{k + 1}"} for k in range(100) if k % 10 != 9]
        s = self.load(change)
        self.assertEqual(s.errors, [])
        self.assertTrue(any("100 pieces" in w for w in s.warnings))
        self.assertEqual(s.html().count('class="node"'), 100)

    def test_pieces_behind_are_drawn_first(self):
        def change(d):
            d["pieces"].append({"id": "long", "name": "L", "category": "network", "shape": "long", "length": 5, "icon": "glyph:app", "at": [3, -4]})
        order = self.load(change).order()
        self.assertLess(order.index("a"), order.index("long"))
        self.assertLess(order.index("long"), order.index("b"))

    def test_rejects_unsafe_svg(self):
        for i, body in enumerate(("<script>1</script>", '<path onload="x()"/>', '<use href="https://example.com/a.svg#b"/>', '<path fill="url(https://example.com)"/>')):
            (self.dir / f"{i}.svg").write_text(f'<svg viewBox="0 0 1 1">{body}</svg>', encoding="utf-8")
            self.assertError(lambda d: d["pieces"][0].update(icon=f"file:{i}.svg"), "external references")

    def test_escapes_text(self):
        def change(d):
            d["title"] = "<b>T</b>"
            d["pieces"][0].update(name="<i>A</i>", text="</script><img src=x onerror=alert(1)>")
        html = self.load(change).html()
        for tag in ("<b>", "<i>A", "<img"):
            self.assertNotIn(tag, html)

    def test_zone_edges_belong_to_the_pieces_inside(self):
        def change(d):
            d["zones"].append({"id": "group", "style": "compute", "rect": [-0.8, -0.8, 2.5, 4]})
            d["pieces"][0]["zone"] = "group"
            d["edges"] = [{"from": "group", "to": "b"}]
            d["flows"] = []
        data = json.loads(re.search(r"const DATA=(.*?),T=DATA", self.load(change).html())[1])
        self.assertEqual(data["pieces"]["a"]["links"], ["b"])
        self.assertEqual(data["pieces"]["b"]["links"], ["group"])


class PackageTest(unittest.TestCase):
    @unittest.skipUnless(iso.ICONS.is_dir(), "run iso.py setup first")
    def test_examples_build_without_warnings_or_external_requests(self):
        for f in sorted((SKILL / "examples").glob("*.json")):
            with self.subTest(f.name):
                s = iso.Spec(f)
                self.assertEqual((s.errors, s.warnings), ([], []))
                self.assertIsNone(re.search(r'(src|href)="https?:|url\(https?:', s.html()))

    def test_versions_agree(self):
        plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
        skill = re.search(r"^  version: (\S+)$", (SKILL / "SKILL.md").read_text(encoding="utf-8"), re.M)[1]
        log = re.search(r"^## (\d\S*)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)[1]
        self.assertEqual({plugin, skill, log}, {iso.VERSION})


if __name__ == "__main__":
    unittest.main()
