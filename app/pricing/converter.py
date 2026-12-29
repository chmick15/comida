from ..domain import convert_quantity


def effective_package_price(price: dict) -> float:
    promo = price.get("promo_price")
    return promo if promo is not None else price["package_price"]


class UnitConverter:
    def convert(self, quantity: float, from_unit: str, to_unit: str) -> float | None:
        return convert_quantity(quantity, from_unit, to_unit)

    def compatible(self, from_unit: str, to_unit: str) -> bool:
        return self.convert(1, from_unit, to_unit) is not None

    def format_in_unit(self, price: dict, target_unit: str) -> float | None:
        if price.get("format_qty") is None or not price.get("format_unit"):
            return None
        return self.convert(price["format_qty"], price["format_unit"], target_unit)

    def unit_price(self, price: dict, target_unit: str) -> float | None:
        format_qty = self.format_in_unit(price, target_unit)
        if not format_qty or format_qty <= 0:
            return None
        return effective_package_price(price) / format_qty
