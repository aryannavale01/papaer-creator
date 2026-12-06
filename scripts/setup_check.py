#!/usr/bin/env python3
"""First-time setup + health check.

Run this once at the start (it is safe to run again any time):
  * checks Python and the libraries the skill needs
  * checks the bundled font used for the PDF papers
  * creates the data folder (neet_data/) and the database
  * checks that chapters.json is consistent
"""

import argparse
import sys

import common


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    common.add_home_arg(parser)
    args = parser.parse_args()
    home = common.home_dir(args.home)

    problems = []
    print("== Checking your computer ==")
    print(f"Python version : {sys.version.split()[0]}")
    if sys.version_info < (3, 9):
        problems.append("Python 3.9 or newer is needed.")

    missing = []
    for module, pip_name in (("reportlab", "reportlab"), ("pymupdf", "pymupdf"),
                             ("PIL", "Pillow")):
        try:
            __import__(module)
            print(f"{module:<14} : OK")
        except ImportError:
            print(f"{module:<14} : MISSING")
            missing.append(pip_name)
    if missing:
        problems.append(
            "Install the missing libraries with:  pip install " + " ".join(missing)
        )

    for font in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf"):
        if not (common.FONT_DIR / font).exists():
            problems.append(f"Font file missing: {common.FONT_DIR / font}")
    if not any("Font" in p for p in problems):
        print("Fonts          : OK")

    # chapters.json consistency
    try:
        data = common.load_chapters()
        for subject, groups in data.get("groups", {}).items():
            valid = set(data["subjects"][subject])
            for group, members in groups.items():
                bad = [m for m in members if m not in valid]
                if bad:
                    problems.append(f"Group '{group}' lists unknown chapters: {bad}")
        total = sum(len(v) for v in data["subjects"].values())
        print(f"Chapter list   : OK ({total} chapters)")
    except Exception as exc:  # noqa: BLE001
        problems.append(f"chapters.json problem: {exc}")

    print("\n== Data folder ==")
    common.init_db(home)
    print(f"Folder   : {home}")
    print(f"Database : {common.db_path(home)}  (ready)")
    for name in common.SUBFOLDERS:
        print(f"  {name}/")

    if problems:
        print("\nPROBLEMS FOUND:")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("\nAll good. Setup complete.")


if __name__ == "__main__":
    main()
