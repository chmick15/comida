import math
from datetime import date

from .converter import UnitConverter, effective_package_price
from .matcher import ProductMatcher


class ProductSelector:
    def __init__(self, matcher: ProductMatcher, converter: UnitConverter):
        self.matcher = matcher
        self.converter = converter

    def select(
        self,
        food: dict,
        prices: list[dict],
        needed: float,
        stock: float,
        on_date: date,
        preferred_price_id: int | None = None,
        rejected_price_ids: set[int] | None = None,
        postal_code: str | None = None,
    ) -> dict:
        rejected = rejected_price_ids or set()
        candidates = [
            item
            for item in self.matcher.candidates(food, prices, on_date)
            if item["id"] not in rejected
            and (not postal_code or not item.get("postal_code") or item["postal_code"] == postal_code)
        ]
        warnings = []
        selected = None
        reason = "automatic"
        if preferred_price_id is not None:
            selected = next((item for item in candidates if item["id"] == preferred_price_id), None)
            if selected:
                reason = "manual"
            else:
                warnings.append("Le produit manuel est incompatible, indisponible ou expiré ; sélection automatique utilisée")
        to_buy = max(0.0, needed - stock)
        ranked = []
        for candidate in candidates:
            format_qty = self.converter.format_in_unit(candidate, food["unit"])
            packages = math.ceil(to_buy / format_qty) if to_buy > 0 and format_qty else 0
            waste = packages * format_qty - to_buy if to_buy > 0 else 0.0
            ranked.append({**candidate, "packages": packages, "waste": waste, "basket_for_needed": packages * effective_package_price(candidate)})
        ranked.sort(key=lambda item: (item["basket_for_needed"], item["unit_price"], item["waste"], item["id"]))
        if selected is None and ranked:
            selected = ranked[0]
            reason = "automatic"
        alternatives = [
            {
                "id": item["id"],
                "product_name": item["product_name"],
                "brand": item["brand"],
                "format_qty": item["format_qty"],
                "format_unit": item["format_unit"],
                "package_price": item["package_price"],
                "promo_price": item.get("promo_price"),
                "unit_price": item["unit_price"],
                "compatibility": item["compatibility"],
                "packages": item["packages"],
                "waste": item["waste"],
                "basket_for_needed": item["basket_for_needed"],
                "selected": selected is not None and item["id"] == selected["id"],
                "source_url": item["source_url"],
                "consulted_on": item["consulted_on"],
                "status": item["status"],
                "availability": item.get("availability"),
                "postal_code": item.get("postal_code"),
            }
            for item in ranked
        ]
        if selected is not None:
            selected = dict(selected)
            selected["selection_reason"] = reason
        return {"selected": selected, "alternatives": alternatives, "warnings": warnings}
