"""python -m cellscene: what each command writes and the code it exits with."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

from support import ROOT, swapped

from cellscene import look
from cellscene.__main__ import main

PROTRUSION = str(ROOT / "examples" / "protrusion.py")
CROWDED = '''
from cellscene import Stage, Style, View, turtle

def stage(instances=True):
    st = Stage(View((0, 0, 600, 300), 50.0), "Crowded", Style(spacing=0.40), instances)
    st.membrane("M", turtle(0.0, [("L", 640)], 0, (-20.0, 150.0)))
    return st
'''


def run(*argv):
    """-> (exit code, stdout, stderr)"""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class CommandLine(unittest.TestCase):
    def test_build_writes_the_committed_example_and_will_not_replace_a_file(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "out" / "p.svg"
            code, out, _ = run("build", PROTRUSION, "-o", str(target))
            self.assertEqual(code, 0)
            self.assertIn("616 lipids", out)
            self.assertEqual(target.read_text(encoding="utf-8"),
                             (ROOT / "examples" / "protrusion.svg").read_text(encoding="utf-8"))
            code, _, err = run("build", PROTRUSION, "-o", str(target))
            self.assertEqual(code, 2)
            self.assertIn("refusing to overwrite", err)
            self.assertEqual(run("build", PROTRUSION, "-o", str(target), "--overwrite")[0], 0)

    def test_build_without_instances_writes_every_lipid_out(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "p.svg"
            self.assertEqual(run("build", PROTRUSION, "-o", str(target), "--no-instances")[0], 0)
            self.assertNotIn("<use", target.read_text(encoding="utf-8"))

    def test_check_passes_an_example_and_fails_a_crowded_membrane(self):
        code, out, _ = run("check", PROTRUSION)
        self.assertEqual(code, 0)
        self.assertIn("16 of 16 checks passed", out)
        with tempfile.TemporaryDirectory() as d:
            scene = Path(d) / "crowded.py"
            scene.write_text(CROWDED, encoding="utf-8")
            code, out, _ = run("check", str(scene))
            self.assertEqual(code, 1)
            self.assertIn("FAIL  no two heads of a row overlap", out)
            self.assertNotIn("now look at it", out)

    def test_what_cannot_be_done_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run("check", str(Path(d) / "missing.py"))[0], 2)
            empty = Path(d) / "empty.py"
            empty.write_text("x = 1\n", encoding="utf-8")
            code, _, err = run("check", str(empty))
            self.assertEqual(code, 2)
            self.assertIn("no stage(instances=True) function", err)
            code, _, err = run("look", PROTRUSION, "--out", d, "--crop", "1,2,3")
            self.assertEqual(code, 2)
            self.assertIn("--crop wants", err)

    def test_look_with_no_renderer_exits_2_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d, swapped(look.shutil, "which", lambda name: None):
            keep = sys.modules.get("cairosvg", "absent")
            sys.modules["cairosvg"] = None
            try:
                code, _, err = run("look", PROTRUSION, "--out", str(Path(d) / "png"))
            finally:
                if keep == "absent":
                    del sys.modules["cairosvg"]
                else:
                    sys.modules["cairosvg"] = keep
            self.assertEqual(code, 2)
            self.assertIn("NOT RENDERED", err)
            self.assertFalse(list(Path(d).rglob("*.png")))

    def test_palette_lists_every_body_colour(self):
        code, out, _ = run("palette")
        self.assertEqual(code, 0)
        for name in ("brick", "teal", "filament_pale", "background"):
            self.assertIn(name, out)


if __name__ == "__main__":
    unittest.main()
