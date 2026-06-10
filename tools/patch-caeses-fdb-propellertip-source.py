import argparse
import base64
import json
import shutil
import sqlite3
from pathlib import Path


def fetch_value(cur, object_id, command_id):
    row = cur.execute(
        "select Value from MODIFIERS where ObjectId = ? and Command = ?",
        (object_id, command_id),
    ).fetchone()
    if row is None:
        raise RuntimeError(f"Missing MODIFIERS row ObjectId={object_id} Command={command_id}.")
    return row[0]


def add_definition_members(definitions, point_names):
    updated = definitions
    for name in point_names:
        marker = f'"|{name}"'
        if marker in updated:
            continue
        entry = f'[F3DPoint,"|{name}","",false,true,false,""]'
        if not updated.endswith("]"):
            raise RuntimeError("Unexpected setdefinitionsandmembersv3 format.")
        updated = updated[:-1] + "," + entry + "]"
    return updated


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fdb", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--object-id", type=int, default=294)
    parser.add_argument("--add-point", action="append", default=[])
    parser.add_argument("--backup", action="store_true")
    parser.add_argument("--summary-out", default="")
    args = parser.parse_args()

    fdb_path = Path(args.fdb)
    source_path = Path(args.source)
    if not fdb_path.exists():
        raise FileNotFoundError(fdb_path)
    if not source_path.exists():
        raise FileNotFoundError(source_path)

    if args.backup:
        backup_path = fdb_path.with_suffix(fdb_path.suffix + ".bak")
        shutil.copy2(fdb_path, backup_path)
    else:
        backup_path = None

    source = source_path.read_text(encoding="utf-8")
    encoded_source = '"[B64]' + base64.b64encode(source.encode("utf-8")).decode("ascii") + '"'

    con = sqlite3.connect(str(fdb_path))
    try:
        cur = con.cursor()
        before_source_len = len(fetch_value(cur, args.object_id, 84))
        before_defs = fetch_value(cur, args.object_id, 81)
        after_defs = add_definition_members(before_defs, args.add_point)

        cur.execute(
            "update MODIFIERS set Value = ? where ObjectId = ? and Command = 84",
            (encoded_source, args.object_id),
        )
        cur.execute(
            "update MODIFIERS set Value = ? where ObjectId = ? and Command = 81",
            (after_defs, args.object_id),
        )
        con.commit()

        summary = {
            "success": True,
            "fdb": str(fdb_path),
            "source": str(source_path),
            "objectId": args.object_id,
            "sourceBytes": len(source.encode("utf-8")),
            "storedSourceCharsBefore": before_source_len,
            "storedSourceCharsAfter": len(encoded_source),
            "addedPointMembers": list(args.add_point),
            "definitionsCharsBefore": len(before_defs),
            "definitionsCharsAfter": len(after_defs),
            "backup": str(backup_path) if backup_path else None,
        }
    finally:
        con.close()

    if args.summary_out:
        Path(args.summary_out).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
