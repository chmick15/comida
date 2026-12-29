import csv
import io
import json
import sqlite3
import unicodedata
from datetime import date

from pydantic import ValidationError

from .domain import convert_quantity
from .models import PriceIn

MAX_IMPORT_BYTES = 2 * 1024 * 1024

FIELD_ALIASES = {
    "food": "food",
    "food_name": "food",
    "ingredient": "food",
    "aliment": "food",
    "product_name": "product_name",
    "product": "product_name",
    "produit": "product_name",
    "brand": "brand",
    "marque": "brand",
    "format_qty": "format_qty",
    "format_quantity": "format_qty",
    "quantite_format": "format_qty",
    "quantity_format": "format_qty",
    "format_unit": "format_unit",
    "unit_format": "format_unit",
    "unite_format": "format_unit",
    "package_price": "package_price",
    "price": "package_price",
    "prix": "package_price",
    "source_url": "source_url",
    "url": "source_url",
    "consulted_on": "consulted_on",
    "date": "consulted_on",
    "status": "status",
    "statut": "status",
    "currency": "currency",
    "devise": "currency",
    "postal_code": "postal_code",
    "code_postal": "postal_code",
    "availability": "availability",
    "disponibilite": "availability",
    "promo_price": "promo_price",
    "prix_promo": "promo_price",
    "valid_from": "valid_from",
    "valid_to": "valid_to",
    "valid_until": "valid_to",
    "external_id": "external_id",
}


class ImportFileTooLarge(ValueError):
    pass


def _key(value: object) -> str:
    normalized = unicodedata.normalize("NFKD", str(value))
    normalized = "".join(character for character in normalized if not unicodedata.combining(character))
    return normalized.strip().lower().replace("-", "_").replace(" ", "_")


def _canonical_row(row: dict) -> dict:
    result = {}
    for key, value in row.items():
        if key is None:
            continue
        normalized = _key(key)
        result[FIELD_ALIASES.get(normalized, normalized)] = value
    return result


def _value(row: dict, field: str, default=None):
    value = row.get(field)
    if value is not None and str(value).strip():
        return value.strip() if isinstance(value, str) else value
    return default


def _decode_rows(filename: str, content: bytes) -> tuple[list[dict], dict]:
    if not content:
        raise ValueError("Le fichier est vide")
    lower_name = filename.lower()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("Le fichier doit être encodé en UTF-8") from error
    if lower_name.endswith(".json"):
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as error:
            raise ValueError(f"JSON invalide : {error.msg}") from error
        defaults = {}
        if isinstance(payload, dict):
            rows = payload.get("prices", payload.get("products"))
            raw_defaults = payload.get("defaults", {})
            if isinstance(raw_defaults, dict):
                defaults.update(_canonical_row(raw_defaults))
            for field in ("source_url", "consulted_on", "status"):
                if field in payload:
                    defaults[field] = payload[field]
            if rows is None and any(field in payload for field in ("food", "food_name", "ingredient", "aliment")):
                rows = [payload]
        elif isinstance(payload, list):
            rows = payload
        else:
            rows = None
        if not isinstance(rows, list):
            raise ValueError("Le JSON doit contenir un tableau de prix ou une clé 'prices'")
        return rows, defaults
    if lower_name.endswith(".csv"):
        try:
            try:
                dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;")
            except csv.Error:
                dialect = csv.excel
            reader = csv.DictReader(io.StringIO(text), dialect=dialect)
            if not reader.fieldnames:
                raise ValueError("Le CSV doit contenir une ligne d’en-tête")
            return list(reader), {}
        except csv.Error as error:
            raise ValueError(f"CSV invalide : {error}") from error
    raise ValueError("Format non pris en charge : utilise un fichier .csv ou .json")


def _prepare_prices(connection: sqlite3.Connection, rows: list[dict], defaults: dict) -> list[tuple[sqlite3.Row, PriceIn]]:
    prepared = []
    for index, raw_row in enumerate(rows, start=1):
        if not isinstance(raw_row, dict):
            raise ValueError(f"Entrée {index} : un objet est attendu")
        row = _canonical_row(raw_row)

        def value(field: str):
            row_value = _value(row, field)
            if row_value is not None and str(row_value).strip():
                return row_value
            return _value(defaults, field)

        food_name = value("food")
        if not food_name:
            raise ValueError(f"Entrée {index} : l’aliment est requis")
        food = connection.execute("SELECT * FROM foods WHERE name = ?", (str(food_name),)).fetchone()
        if not food:
            raise ValueError(f"Entrée {index} : aliment introuvable « {food_name} ». Crée d’abord cet aliment.")
        try:
            price = PriceIn(
                food_id=food["id"],
                product_name=value("product_name"),
                brand=value("brand"),
                format_qty=value("format_qty"),
                format_unit=value("format_unit"),
                package_price=value("package_price"),
                source_url=value("source_url"),
                consulted_on=value("consulted_on"),
                status=value("status") or "partial",
                currency=value("currency") or "EUR",
                postal_code=value("postal_code"),
                availability=value("availability") or "unknown",
                promo_price=value("promo_price"),
                valid_from=value("valid_from"),
                valid_to=value("valid_to"),
                external_id=value("external_id"),
            )
            price.validate_dates()
        except (ValidationError, TypeError, ValueError) as error:
            raise ValueError(f"Entrée {index} : {error}") from error
        if price.format_qty is None or price.format_unit is None:
            raise ValueError(f"Entrée {index} : le format et son unité sont requis")
        if not price.source_url or not price.consulted_on:
            raise ValueError(f"Entrée {index} : la source et la date de consultation sont requises")
        try:
            date.fromisoformat(price.consulted_on)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Entrée {index} : consulted_on doit être une date ISO") from error
        if convert_quantity(1, price.format_unit, food["unit"]) is None:
            raise ValueError(
                f"Entrée {index} : format {price.format_unit} incompatible avec l’unité {food['unit']} de l’aliment"
            )
        prepared.append((food, price))
    return prepared


def import_mercadona_prices(
    connection: sqlite3.Connection,
    filename: str,
    content: bytes,
    default_source_url: str | None = None,
    default_consulted_on: str | None = None,
    default_status: str = "partial",
) -> dict:
    if len(content) > MAX_IMPORT_BYTES:
        raise ImportFileTooLarge("Le fichier ne doit pas dépasser 2 Mo")
    rows, file_defaults = _decode_rows(filename, content)
    if not rows:
        raise ValueError("Le fichier ne contient aucun prix")
    defaults = dict(file_defaults)
    for field, value in (
        ("source_url", default_source_url),
        ("consulted_on", default_consulted_on),
        ("status", default_status),
    ):
        if value is not None:
            defaults[field] = value
    prepared = _prepare_prices(connection, rows, defaults)
    inserted = []
    duplicates = 0
    with connection:
        for food, price in prepared:
            values = price.model_dump()
            duplicate = connection.execute(
                """
                SELECT id FROM prices
                WHERE food_id = :food_id AND product_name = :product_name AND brand IS :brand
                  AND format_qty = :format_qty AND format_unit = :format_unit
                  AND package_price = :package_price AND source_url = :source_url
                  AND consulted_on = :consulted_on AND status = :status AND currency = :currency
                  AND postal_code IS :postal_code AND availability = :availability
                  AND promo_price IS :promo_price AND valid_from IS :valid_from
                  AND valid_to IS :valid_to AND external_id IS :external_id
                """,
                values,
            ).fetchone()
            if duplicate:
                duplicates += 1
                continue
            cursor = connection.execute(
                """
                INSERT INTO prices
                  (food_id, product_name, brand, format_qty, format_unit, package_price,
                   source_url, consulted_on, status, currency, postal_code, availability,
                   promo_price, valid_from, valid_to, external_id)
                VALUES
                  (:food_id, :product_name, :brand, :format_qty, :format_unit, :package_price,
                   :source_url, :consulted_on, :status, :currency, :postal_code, :availability,
                   :promo_price, :valid_from, :valid_to, :external_id)
                """,
                values,
            )
            inserted.append(dict(connection.execute("SELECT * FROM prices WHERE id = ?", (cursor.lastrowid,)).fetchone()))
    return {"imported": len(inserted), "duplicates": duplicates, "prices": inserted}
