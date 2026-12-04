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
        self.says(f"{total} tests discovered in a standard-library environment")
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
        for number in ("4 km", "0.700", "0.677", "0.691", "0.690", "10.0 and 11.7 S"):
            self.assertIn(number, measured, number)
            self.says(number.replace(" and ", " to "))
        self.says(f"{st.counts['clouds']:,} clouds, {st.counts['craters']} craters, "
                  f"{st.counts['patches']} patches")
        self.says(f"a stack of\n{len(scene.SHADE_LEVELS)} black shapes")
        implied = scene.implied()
        self.says(f"{implied['earth_above_horizon']:.1f} degrees up")
        here = ROOT / "examples" / "earthrise" / "reference"
        film, edge = (json.loads((here / name).read_text()) for name in ("frame.json", "limb.json"))
        report = test_earthrise.report
        lens = report.lens(lambda *a: None, implied)
        under = 100 * (1 - lens["fitted"] / lens["data_sheet"])
        over = 100 * (lens["fitted"] / lens["named"] - 1)
        low, high = lens["range_mm"]
        flat = " ".join(README.split())
        for said in (f"the Earth's radius is {edge['earth']['radius_mm']:.3f} mm",
                     f"was {implied['earth_distance']:,.0f} km away, so the lens was {lens['fitted_mm']:.1f} mm",
                     f"{film['copy']['width_mm']:.2f} mm of film wide, takes in {lens['fitted']:.2f} degrees",
                     f"gives {report.LENS_DATA_SHEET} mm, {lens['data_sheet']:.2f} degrees: the fit is {under:.1f} % under",
                     f'"{report.LENS_NAMED:.0f}-mm", {lens["named"]:.2f} degrees: {over:.1f} % over',
                     f"the lens is {low:.1f} to {high:.1f} mm",
                     # the third check: what was guessed, what cancelled it, and what the 0.7 % was
                     f"stood {100 * (1 - lens['as_the_copy_reads'] / lens['named']):.1f} % under a 250 mm lens",
                     f"at {scene.HORIZON_HEIGHT} km, which is {100 * lens['air']:.2f} % of the Earth's radius",
                     f"that takes {-100 * lens['flattening']:.2f} % off",
                     f"read {100 * lens['copy_beyond']:.1f} % outside the edge",
                     f"the fit has {lens['fitted']:.2f} degrees",
                     f"the maker's data sheet has {report.LENS_DATA_SHEET} mm",
                     f"moved from 12.52 to {lens['as_the_copy_reads']:.2f} degrees: away from the {lens['named']:.2f} that"):
            self.assertIn(said, flat, said)
        # the fourth check: the lens's own calibration was not found, and what two sister lenses say
        one, two = lens["sisters"]
        both = lambda fmt, key: " and ".join(format(row[key], fmt) for row in (one, two))    # noqa: E731
        more = sorted(100 * row["fit_over"] for row in (one, two))
        shorter = [100 * (1 - row["centre"] / row["calibrated"]) for row in (one, two)]
        self.assertEqual(f"{shorter[0]:.1f}", f"{shorter[1]:.1f}")
        self.assertLess(max(abs(row["calibrated"] / report.LENS_NAMED - 1) for row in (one, two)), 0.003)
        for said in (f"have {both('.3f', 'calibrated')} mm, balanced across the frame, and {both('.2f', 'centre')} mm "
                     f"at the frame's centre",
                     f"with the camera bent as they bend, the fit is {more[0]:.1f} and {more[1]:.1f} % over those",
                     f"Their calibrated focal lengths are {both('.3f', 'calibrated')} mm",
                     f"by {100 * one['pincushion']:.2f} and {100 * two['pincushion']:.2f} % at 38 mm from the centre "
                     f"(the maker's sheet has {100 * report.LENS_DATA_SHEET_PINCUSHION[1]:.2f} %)",
                     f"those two lenses are {both('.2f', 'centre')} mm: {shorter[0]:.1f} % shorter",
                     f"the Earth is {lens['earth_from_centre_mm']:.0f} mm from the middle of the frame",
                     f"the fit has {min(row['fit_centre_mm'] for row in (one, two)):.1f} mm there",
                     f"spacecraft {max(row['moved_km'] for row in (one, two)):.1f} km from where the pinhole has it",
                     f"That is {more[0]:.1f} and {more[1]:.1f} % over the two sister lenses and "
                     f"{100 * lens['over_the_sheet']:.1f} % over the maker's sheet",
                     "the sister lenses calibrate within 0.3 % of 250 mm"):
            self.assertIn(said, flat, said)
        self.assertNotIn("says its calibrated focal length", flat)       # withdrawn: it was a guess
        printed = re.sub(r"\s+", " ", measured)
        for line in (f"{film['copy']['width_mm']:.2f} mm of film wide, takes in {lens['fitted']:.2f} degrees",
                     f"so the lens was {lens['fitted_mm']:.1f} mm",
                     f"(the fit is {under:.1f} % under)", f"(the fit is {over:.1f} % over)",
                     f"is inside {low:.1f} to {high:.1f} mm; the name's 250 is outside",
                     f"With the copy's radius the fit is {lens['as_the_copy_reads']:.2f} degrees",
                     f"{100 * lens['flattening']:+.2f} % in its radius", f"sightings: {100 * lens['air']:+.2f} %",
                     f"Together {100 * lens['together']:+.2f} %",
                     f"the fit has {min(row['fit_centre_mm'] for row in (one, two)):.1f} mm there where the pinhole "
                     f"has {lens['fitted_mm']:.1f}",
                     f"That is {more[0]:.1f} and {more[1]:.1f} % over the two sister lenses' centre figures, and "
                     f"{100 * lens['over_the_sheet']:.1f} % over Zeiss's sheet",
                     "does not give the result. None was found"):
            self.assertIn(line, printed, line)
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
