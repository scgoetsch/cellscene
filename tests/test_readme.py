"""The README does not drift from the code it describes."""
import json
import re
import unittest

from support import EXAMPLES, ROOT

import cellscene

README = (ROOT / "README.md").read_text(encoding="utf-8")


class Readme(unittest.TestCase):
    def says(self, words):
        self.assertTrue(words in README, f"the README does not say {words!r}")

    def test_the_scene_it_prints_is_the_first_example_exactly(self):
        blocks = re.findall(r"```python\n(.*?)```", README, re.S)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0], (ROOT / "examples" / "first_scene.py").read_text(encoding="utf-8"))

    def test_every_file_it_links_exists(self):
        for target in re.findall(r"\]\(([^)#]+)\)", README):
            if not target.startswith("http"):
                with self.subTest(link=target):
                    self.assertTrue((ROOT / target).is_file(), target)
        for name in EXAMPLES:
            self.says(f"examples/{name}.py")

    def test_every_stage_call_it_names_exists(self):
        calls = set(re.findall(r"`st\.(\w+)\(", README))
        self.assertGreaterEqual(len(calls), 12)
        for call in calls:
            with self.subTest(call=call):
                self.assertTrue(callable(getattr(cellscene.Stage, call, None)), call)

    def test_the_counts_it_states_are_the_counts(self):
        from test_faults import CASES
        from test_renderers import FAULTS
        from cellscene.checks import check_scene
        from support import example
        self.says(f"**{len(CASES)} deliberate faults against the checks**")
        self.says(f"**{len(FAULTS)} deliberate faults against the renderer comparison**")
        most = max(len(check_scene(example(name).stage)) for name in EXAMPLES)
        self.assertEqual(most, 16)
        self.assertEqual(len(re.findall(r"(?m)^\d+\. ", README)), most)
        self.says("616 lipids")
        code = [line for line in (ROOT / "examples" / "protrusion.py").read_text().split('"""')[2]
                .splitlines() if line.strip() and not line.strip().startswith("#")]
        self.says(f"{len(code)} lines of code")
        ratios = [len(example(n).stage(instances=False).svg()) / len(example(n).stage().svg())
                  for n in EXAMPLES]
        self.says(f"{min(ratios):.1f} to {max(ratios):.1f} times the size")
        total = unittest.defaultTestLoader.discover(str(ROOT / "tests")).countTestCases()
        self.says(f"{total} tests, standard library only")
        import test_earthrise
        self.says(f"**{len(test_earthrise.FAULTS)} deliberate faults against the Earthrise scene**")
        flat = [name for name, _, _ in check_scene(test_earthrise.earthrise.stage)][5:]
        self.assertEqual(len(flat), 4)
        for name in flat:
            self.says("- " + name)
        st = example("protrusion").stage()
        self.assertEqual(sum(len(row) for mem in st.membranes for row in mem["rows"].values()), 616)

    def test_what_it_says_of_earthrise_is_what_the_report_and_the_scene_say(self):
        import test_earthrise
        scene, st = test_earthrise.scene, test_earthrise.earthrise.stage()
        measured = (ROOT / "docs" / "earthrise-measured.txt").read_text(encoding="utf-8")
        fitted = f"{scene.LONGITUDE:.1f} E  {-scene.LATITUDE:.1f} S"
        self.assertIn(fitted, measured)
        self.says(f"{scene.LONGITUDE:.1f} E, {-scene.LATITUDE:.1f} S")
        for number in ("5 km", "0.700", "0.677", "0.690", "0.689", "10.0 and 11.7 S"):
            self.assertIn(number, measured, number)
            self.says(number.replace(" and ", " to "))
        self.says(f"{st.counts['clouds']:,} clouds, {st.counts['craters']} craters, "
                  f"{st.counts['patches']} patches")
        self.says(f"a stack of\n{len(scene.SHADE_LEVELS)} black shapes")
        self.says(f"{scene.implied()['earth_above_horizon']:.1f} degrees up")
        film = json.loads((ROOT / "examples" / "earthrise" / "reference" / "frame.json").read_text())
        views = [r["field_of_view"] for r in film["earth_edge"]["readings"].values()]
        record, fitted = film["field_of_view"]["record"], film["field_of_view"]["fitted"]
        blur = 100 * film["earth_edge"]["falls_over_share_of_radius"]
        for said in (f"{film['copy']['width_mm']:.2f} mm of film wide", f"a field of view of {record:.2f} degrees",
                     f"has {fitted:.2f} degrees: {100 * (1 - fitted / record):.1f} % under",
                     f"blurred over {blur:.1f} % of its radius", f"from {min(views):.2f} to {max(views):.2f}"):
            self.says(said)
        flat = re.sub(r"\s+", " ", measured)
        for printed in (f"{film['copy']['width_mm']:.2f} mm of film {record:.2f} degrees",
                        f"fitted from the photograph {fitted:.2f} degrees",
                        f"(the fit is {100 * (1 - fitted / record):.1f} % under)",
                        f"blurred over {blur:.1f} % of its radius",
                        f"from {min(views):.2f} to {max(views):.2f} degrees", "is inside that range"):
            self.assertIn(printed, flat)
        self.assertIn(f"moved from 12.52 to {fitted:.2f} degrees", " ".join(README.split()))
        when = scene.WHEN[3] * 3600
        self.says(f"{int(when // 3600)}:{int(when % 3600 // 60)}:{when % 60:.1f} UT")
        compared = (ROOT / "docs" / "earthrise-renderers.txt").read_text(encoding="utf-8")
        worst = re.search(r"shapes \(no type\).*worst pixel (\d+) \(limit", compared).group(1)
        self.says(f"agree on this scene to {worst} levels of 255")
        self.assertIn("the two renderers agree on the shapes, on instances", compared)

    def test_the_version_is_the_same_in_both_places(self):
        toml = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{cellscene.__version__}"', toml)


if __name__ == "__main__":
    unittest.main()
