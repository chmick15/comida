from datetime import date

from .converter import UnitConverter
from .normalizer import IngredientNormalizer


def is_current_price(price: dict, on_date: date) -> bool:
    if price.get("status") in {"obsolete", "unavailable"}:
        return False
    if price.get("availability") == "unavailable":
        return False
    reference = on_date.isoformat()
    if price.get("valid_from") and price["valid_from"] > reference:
        return False
    if price.get("valid_to") and price["valid_to"] < reference:
        return False
    return True


class ProductMatcher:
    def __init__(self, normalizer: IngredientNormalizer, converter: UnitConverter):
        self.normalizer = normalizer
        self.converter = converter

    def candidates(self, food: dict, prices: list[dict], on_date: date) -> list[dict]:
        candidates = []
        for price in prices:
            if price.get("currency") not in {None, "EUR"}:
                continue
            if not is_current_price(price, on_date):
                continue
            if not price.get("format_qty") or not price.get("format_unit"):
                continue
            if not self.converter.compatible(price["format_unit"], food["unit"]):
                continue
            if price["food_id"] == food["id"]:
                compatibility = 1.0
            else:
                compatibility = self.normalizer.score(food["name"], price["product_name"])
                if compatibility < 0.75:
                    continue
            candidate = dict(price)
            candidate["compatibility"] = compatibility
            candidate["unit_price"] = self.converter.unit_price(price, food["unit"])
            if candidate["unit_price"] is None:
                continue
            candidates.append(candidate)
        return sorted(candidates, key=lambda item: (-item["compatibility"], item["unit_price"], item["package_price"], item["id"]))
