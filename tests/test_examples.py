"""The examples: every check passes, and the committed SVG is what the scene file writes."""
import unittest

from support import EXAMPLES, ROOT, check_scene, example, overlap


class Examples(unittest.TestCase):
    def test_every_check_passes(self):
        for name in EXAMPLES:
            with self.subTest(example=name):
                results = check_scene(example(name).stage)
                self.assertGreaterEqual(len(results), 15)
                self.assertEqual([n for n, ok, _ in results if not ok], [])

    def test_committed_svg_is_what_the_scene_writes(self):
        for name in EXAMPLES:
            with self.subTest(example=name):
                committed = (ROOT / "examples" / f"{name}.svg").read_text(encoding="utf-8")
                self.assertEqual(example(name).stage().svg(), committed,
                                 f"rebuild with: python -m cellscene build examples/{name}.py "
                                 f"-o examples/{name}.svg --overwrite")

    def test_the_examples_use_what_they_are_there_to_show(self):
        protrusion, vesicles, swatches = (example(n).stage() for n in
                                          ("protrusion", "vesicles", "swatches"))
        self.assertEqual(len(protrusion.pairs), 1)
        self.assertTrue(any(a["dotted"] for a in protrusion.arrows))
        self.assertEqual(sum(m["path"].closed for m in vesicles.membranes), 2)
        self.assertFalse(vesicles.pairs)
        self.assertTrue(any(a["both"] for a in swatches.arrows))
        self.assertTrue(swatches.sheaths)

    def test_a_covered_label_is_lifted_and_the_checks_still_pass(self):
        st = overlap()
        st.svg()
        self.assertEqual([lab["lifted"] for lab in st.labels], [True, False])
        self.assertEqual([n for n, ok, _ in check_scene(overlap) if not ok], [])

    def test_no_instances_writes_no_use_element(self):
        for name in EXAMPLES:
            with self.subTest(example=name):
                self.assertNotIn("<use", example(name).stage(instances=False).svg())


if __name__ == "__main__":
    unittest.main()
