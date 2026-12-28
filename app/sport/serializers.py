import sqlite3

from ..domain import parse_json_fields


def exercise_with_media(connection: sqlite3.Connection, row: dict) -> dict:
    item = parse_json_fields(
        row,
        ["primary_muscles", "secondary_muscles", "instructions", "common_errors", "easier_variants", "harder_variants"],
    )
    media = []
    for media_row in connection.execute(
        "SELECT * FROM exercise_media WHERE exercise_id = ? ORDER BY frame_order, id", (item["id"],)
    ):
        entry = dict(media_row)
        if entry.get("path") and not entry.get("url"):
            entry["url"] = "/static/" + entry["path"]
        media.append(entry)
    item["media"] = media
    return item
