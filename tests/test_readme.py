"""The README does not drift from the code it describes."""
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
        st = example("protrusion").stage()
        self.assertEqual(sum(len(row) for mem in st.membranes for row in mem["rows"].values()), 616)

    def test_the_version_is_the_same_in_both_places(self):
        toml = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{cellscene.__version__}"', toml)


if __name__ == "__main__":
    unittest.main()
