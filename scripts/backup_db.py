#!/usr/bin/env python3
"""Backups of the question database.

Backups are also taken automatically before every change, so this is mostly
for restoring after a mistake.

  backup_db.py create            make a backup now
  backup_db.py list              show available backups (newest last)
  backup_db.py restore FILE --yes   put an older backup back (the current
                                    database is backed up first)
"""

import argparse
import shutil

import common


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("create")
    sub.add_parser("list")
    p = sub.add_parser("restore")
    p.add_argument("file", help="backup file name (from 'list') or full path")
    p.add_argument("--yes", action="store_true")
    args = parser.parse_args()
    home = common.home_dir(args.home)

    if args.cmd == "create":
        path = common.backup_db(home, "manual")
        if not path:
            common.die("There is no database to back up yet.")
        print(f"Backup saved: {path}")
    elif args.cmd == "list":
        files = sorted((home / "backups").glob("questions_*.db"))
        if not files:
            print("No backups yet.")
        for f in files:
            print(f"{f.name}   ({f.stat().st_size // 1024} KB)")
    else:
        source = home / "backups" / args.file
        if not source.exists():
            source = common.Path(args.file).expanduser()
        if not source.exists():
            common.die(f"Backup file not found: {args.file}")
        if not args.yes:
            print(f"This would replace your current database with {source.name}.\n"
                  f"Anything added after that backup will be lost "
                  f"(the current database is backed up first). "
                  f"Run again with --yes to continue.")
            return
        saved = common.backup_db(home, "before_restore")
        shutil.copyfile(source, common.db_path(home))
        print(f"Restored {source.name}.")
        if saved:
            print(f"Your previous database was saved as {saved.name}")


if __name__ == "__main__":
    main()
