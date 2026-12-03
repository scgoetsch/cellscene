"""python -m cellscene: build, check, look at and compare scenes.

  build SCENE.py -o OUT.svg     write the drawing (refuses to overwrite without --overwrite)
  check SCENE.py [...]          run the checks on what the scene writes
  look  SCENE.py|FILE.svg       render PNGs to look at: overview, --tiles, --crop, --grid
  renderers SCENE.py [...]      compare how cairosvg and librsvg draw the scene
  palette                       list the body colours and named colours of the default Style

A scene file is a Python file with a function  stage(instances=True) -> Stage.

Exit 0: done, and every check passed. 1: a check failed, a render is blank, or the renderers
disagree. 2: it could not be done (no such file, no renderer, a file in the way).
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path


def die(message: str):
    print("cellscene: " + message, file=sys.stderr)
    raise SystemExit(2)


def load_scene(path):
    """-> the scene file's stage function."""
    path = Path(path)
    if not path.is_file():
        die(f"no such scene file: {path}")
    spec = importlib.util.spec_from_file_location("cellscene_scene_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if not callable(getattr(module, "stage", None)):
        die(f"{path} has no stage(instances=True) function")
    return module.stage


def cmd_build(a) -> int:
    make = load_scene(a.scene)
    target = Path(a.output)
    if target.exists() and not a.overwrite:
        die(f"refusing to overwrite {target} (pass --overwrite)")
    st = make(instances=not a.no_instances)
    text = st.svg()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    lipids = sum(len(row) for mem in st.membranes for row in mem["rows"].values())
    print(f"{target}  {len(text) / 1024:.0f} KB  {lipids} lipids  {len(st.bodies)} bodies  "
          f"{len(st.labels)} labels  {len(st.texts)} captions  {len(st.arrows)} arrows")
    return 0


def cmd_check(a) -> int:
    from .checks import check_scene
    failed = total = 0
    for scene in a.scenes:
        make = load_scene(scene)
        print(f"{scene}")
        for name, ok, detail in check_scene(make):
            total += 1
            failed += not ok
            print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    print(f"cellscene check: {total - failed} of {total} checks passed"
          + ("" if failed else ". These checks cannot see what you meant: now look at it."))
    return 1 if failed else 0


def cmd_look(a) -> int:
    from . import look
    source = Path(a.source)
    if not source.is_file():
        die(f"no such file: {source}")
    svg = (load_scene(source)().svg() if source.suffix == ".py"
           else source.read_text(encoding="utf-8"))
    crop = tiles = None
    try:
        if a.crop:
            crop = tuple(float(v) for v in a.crop.split(","))
            if len(crop) != 4 or crop[2] <= 0 or crop[3] <= 0:
                raise ValueError
        if a.tiles:
            tiles = tuple(int(v) for v in a.tiles.lower().split("x"))
            if len(tiles) != 2 or min(tiles) < 1:
                raise ValueError
    except ValueError:
        die("--crop wants X,Y,W,H and --tiles wants RxC, e.g. --crop 600,200,400,300 --tiles 2x3")
    try:
        code = look.look(svg, source.stem, a.out, a.width, a.max_side, crop, tiles, a.grid, a.bg,
                         a.renderer)
    except look.NotRendered as e:
        die(f"NOT RENDERED: {e}")
    if code:
        print("cellscene look: the overview is BLANK: nothing was drawn in view", file=sys.stderr)
    return code


def cmd_renderers(a) -> int:
    from . import renderers
    try:
        return renderers.main(a.scenes, [load_scene(s) for s in a.scenes], a.save)
    except renderers.NotCompared as e:
        die(f"NOT COMPARED: {e}")


def cmd_palette(a) -> int:
    from .style import Style
    s = Style()
    print("body colours (name, colour, pale tint, label ink):")
    for name, (base, pale, ink) in s.palette.items():
        print(f"  {name:14s} {base}  {pale}  {ink or '-'}")
    print("named colours:")
    for name, value in s.colours.items():
        print(f"  {name:14s} {value}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m cellscene", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("build", help="write a scene's SVG")
    p.add_argument("scene")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--no-instances", action="store_true",
                   help="write every lipid out in full instead of reusing one definition")
    p.add_argument("--overwrite", action="store_true")
    p.set_defaults(run=cmd_build)
    p = sub.add_parser("check", help="run the checks on what a scene writes")
    p.add_argument("scenes", nargs="+")
    p.set_defaults(run=cmd_check)
    p = sub.add_parser("look", help="render PNGs to look at")
    p.add_argument("source", help="a scene file (.py) or an SVG file")
    p.add_argument("--out", required=True, help="directory for the PNGs")
    p.add_argument("--width", type=int, default=1400, help="pixels across each PNG")
    p.add_argument("--max-side", type=int, default=2000,
                   help="shrink a PNG that would be taller than this (use --tiles for detail)")
    p.add_argument("--tiles", metavar="RxC", help="also render R rows x C columns of close-ups")
    p.add_argument("--crop", metavar="X,Y,W,H", help="one region, in page pixels")
    p.add_argument("--grid", nargs="?", const=0.0, type=float, default=None, metavar="STEP",
                   help="overlay a labelled grid; STEP in page pixels (default: chosen for you)")
    p.add_argument("--bg", default="#ffffff", help="paper colour, or 'none'")
    p.add_argument("--renderer", default="auto", choices=("auto", "librsvg", "cairosvg"))
    p.set_defaults(run=cmd_look)
    p = sub.add_parser("renderers", help="compare how cairosvg and librsvg draw a scene")
    p.add_argument("scenes", nargs="+")
    p.add_argument("--save", help="keep the renders and difference pictures here (a new directory)")
    p.set_defaults(run=cmd_renderers)
    p = sub.add_parser("palette", help="list the default Style's colours")
    p.set_defaults(run=cmd_palette)
    a = ap.parse_args(argv)
    return a.run(a)


if __name__ == "__main__":
    sys.exit(main())
