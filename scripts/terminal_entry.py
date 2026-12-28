import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import data_dir_from_env
from app.database import connect, init_db
from app.terminal_entry import EntryError, import_recipes, save_product, save_recipe

UNITS = ("g", "kg", "ml", "l", "unit")
STATUSES = ("verified", "partial", "estimated", "unverified", "obsolete", "unavailable")
MAX_IMPORT_BYTES = 2 * 1024 * 1024


def _ask(input_fn, prompt: str, default=None, required: bool = False):
    suffix = f" [{default}]" if default is not None else ""
    value = input_fn(f"{prompt}{suffix}: ").strip()
    if not value:
        if default is not None:
            return str(default)
        if required:
            raise EntryError(f"{prompt} est requis")
        return None
    return value


def _choice(input_fn, output_fn, prompt: str, choices: tuple[str, ...], default: str):
    while True:
        value = (_ask(input_fn, prompt, default, True) or "").lower()
        if value in choices:
            return value
        output_fn(f"Choix possibles : {', '.join(choices)}")


def _yes_no(input_fn, output_fn, prompt: str):
    while True:
        value = (_ask(input_fn, prompt, required=True) or "").lower()
        if value in {"o", "oui", "yes", "y"}:
            return True
        if value in {"n", "non", "no"}:
            return False
        if value in {"?", "inconnu", "unknown"}:
            return None
        output_fn("Réponds o, n ou ?")


def _number(input_fn, prompt: str, default=None, required: bool = False):
    value = _ask(input_fn, prompt, default, required)
    if value is None:
        return None
    try:
        return float(str(value).replace(",", "."))
    except ValueError as error:
        raise EntryError(f"{prompt} doit être un nombre") from error


def _integer(input_fn, prompt: str, default=None, required: bool = False):
    value = _number(input_fn, prompt, default, required)
    if value is None:
        return None
    if not value.is_integer():
        raise EntryError(f"{prompt} doit être un entier")
    return int(value)


def _date(input_fn, prompt: str, default: str | None = None) -> str:
    value = _ask(input_fn, prompt, default or date.today().isoformat(), True)
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError) as error:
        raise EntryError(f"{prompt} doit être une date ISO") from error


def product_interactive(connection, input_fn=input, output_fn=print) -> dict:
    output_fn("Saisie locale d’un produit — aucune connexion réseau.")
    name = _ask(input_fn, "Nom de l’aliment", required=True)
    existing = connection.execute("SELECT * FROM foods WHERE name = ?", (name,)).fetchone()
    food_data = {"name": name}
    if existing is None:
        food_data["unit"] = _choice(input_fn, output_fn, "Unité de base", UNITS, "g")
        excluded = _yes_no(
            input_fn,
            output_fn,
            "Contient de la viande, du poisson ou du lait de vache ? [o/n]",
        )
        if excluded is None:
            raise EntryError("Confirme explicitement o ou n pour les exclusions")
        food_data["excluded"] = excluded
        if excluded:
            food_data["exclusion_reason"] = _ask(
                input_fn, "Raison de l’exclusion", required=True
            )
    else:
        output_fn(f"Aliment existant utilisé : {existing['name']} (id {existing['id']}).")

    exists = _yes_no(
        input_fn,
        output_fn,
        "As-tu vérifié que ce produit existe chez Mercadona ? [o/n/?]",
    )
    if exists is not True:
        if existing is None:
            food_data["status"] = "unavailable" if exists is False else "unverified"
            result = save_product(connection, {"food": food_data})
            output_fn("Aliment enregistré sans prix, car l’existence n’est pas confirmée.")
        else:
            result = {"food_id": existing["id"], "price_created": False}
            output_fn("Aucun prix enregistré.")
        return result

    if existing is None:
        food_data["status"] = "unverified"
    product_name = _ask(input_fn, "Nom exact du produit Mercadona", name, True)
    price_data = {
        "product_name": product_name,
        "brand": _ask(input_fn, "Marque (vide si inconnue)"),
        "format_qty": _number(input_fn, "Quantité du format", required=True),
        "format_unit": _choice(input_fn, output_fn, "Unité du format", UNITS, food_data.get("unit", "g")),
        "package_price": _number(input_fn, "Prix du format en €", required=True),
        "source_url": _ask(input_fn, "URL exacte du produit", required=True),
        "consulted_on": _date(input_fn, "Date de consultation"),
        "status": _choice(input_fn, output_fn, "Statut du prix", STATUSES, "partial"),
    }
    image_url = _ask(input_fn, "URL de l’image (vide pour ignorer)")
    if image_url:
        image_status = _choice(input_fn, output_fn, "Statut de l’image", STATUSES, "unverified")
        food_data.update(
            {
                "image_url": image_url,
                "image_source_url": _ask(
                    input_fn, "URL source de l’image", price_data["source_url"]
                ),
                "image_license": _ask(
                    input_fn,
                    "Licence de l’image",
                    required=image_status in {"verified", "partial"},
                ),
                "image_consulted_on": _date(input_fn, "Date de consultation de l’image", price_data["consulted_on"]),
                "image_status": image_status,
            }
        )
    result = save_product(connection, {"food": food_data, "price": price_data})
    output_fn("Produit enregistré localement. L’image n’a pas été téléchargée.")
    return result


def recipe_interactive(connection, input_fn=input, output_fn=print) -> dict:
    output_fn("Saisie manuelle d’une recette sourcée — aucune page ne sera consultée automatiquement.")
    name = _ask(input_fn, "Nom de la recette", required=True)
    source_url = _ask(input_fn, "URL exacte de la recette source", required=True)
    data = {
        "name": name,
        "source_url": source_url,
        "consulted_on": _date(input_fn, "Date de consultation"),
        "category": _ask(input_fn, "Catégorie (vide si inconnue)"),
        "portions": _integer(input_fn, "Portions de base", 1, True),
        "prep_minutes": _integer(input_fn, "Temps de préparation en minutes"),
        "instructions": _ask(input_fn, "Instructions (une ligne ; utilise le JSON pour plusieurs lignes)"),
        "adaptations": _ask(input_fn, "Adaptations réalisées par rapport à la source"),
        "status": _choice(input_fn, output_fn, "Statut de la recette", STATUSES, "partial"),
    }
    ingredients = []
    while True:
        ingredient_name = _ask(
            input_fn,
            "Ingrédient (vide pour terminer)",
            required=not ingredients,
        )
        if not ingredient_name:
            break
        food_name = _ask(input_fn, "Nom de l’aliment existant (vide si non lié)")
        food = connection.execute("SELECT * FROM foods WHERE name = ?", (food_name,)).fetchone() if food_name else None
        if food_name and food is None:
            output_fn(f"Aliment non trouvé : {food_name}. L’ingrédient restera non lié.")
        ingredient = {
            "name": ingredient_name,
            "quantity": _number(input_fn, "Quantité", required=True),
            "unit": _choice(input_fn, output_fn, "Unité", UNITS, "g"),
        }
        if food:
            ingredient["food_id"] = food["id"]
        ingredients.append(ingredient)
    data["ingredients"] = ingredients
    compatible = _yes_no(
        input_fn,
        output_fn,
        "Confirme qu’aucun ingrédient n’est de la viande, du poisson ou du lait de vache ? [o/n]",
    )
    if compatible is not True:
        raise EntryError("La recette n’a pas été enregistrée : confirmation des exclusions requise")
    data["exclusions_confirmed"] = True
    result = save_recipe(connection, data)
    output_fn("Recette enregistrée localement avec sa source et ses adaptations.")
    return result


def import_recipes_file(connection, filename: str) -> dict:
    path = Path(filename)
    if path.stat().st_size > MAX_IMPORT_BYTES:
        raise EntryError("Le fichier ne doit pas dépasser 2 Mo")
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        raise EntryError(f"JSON invalide : {error.msg}") from error
    return import_recipes(connection, payload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Saisie locale Comida, sans appel réseau")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("product", help="Saisir un produit, son prix et son image")
    commands.add_parser("recipe", help="Saisir une recette sourcée")
    import_command = commands.add_parser("import-recipes", help="Importer un JSON local de recettes")
    import_command.add_argument("file")
    args = parser.parse_args(argv)
    try:
        data_dir = data_dir_from_env()
        init_db(data_dir / "nutrition-sport.sqlite3")
        connection = connect(data_dir / "nutrition-sport.sqlite3")
        try:
            if args.command == "product":
                result = product_interactive(connection)
            elif args.command == "recipe":
                result = recipe_interactive(connection)
            else:
                result = import_recipes_file(connection, args.file)
        finally:
            connection.close()
    except (EntryError, OSError, sqlite3.Error, ValueError) as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
