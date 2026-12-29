import re
import unicodedata


class IngredientNormalizer:
    def normalize(self, value: str) -> str:
        decomposed = unicodedata.normalize("NFKD", value or "")
        without_accents = "".join(character for character in decomposed if not unicodedata.combining(character))
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", without_accents.lower())).strip()

    def tokens(self, value: str) -> set[str]:
        normalized = self.normalize(value)
        return set(normalized.split()) if normalized else set()

    def score(self, ingredient_name: str, product_name: str) -> float:
        ingredient = self.normalize(ingredient_name)
        product = self.normalize(product_name)
        if not ingredient or not product:
            return 0.0
        if ingredient == product:
            return 1.0
        ingredient_tokens = self.tokens(ingredient)
        product_tokens = self.tokens(product)
        if ingredient_tokens and ingredient_tokens <= product_tokens:
            return 0.85
        if len(ingredient_tokens) > 1 and len(product_tokens) > 1:
            overlap = len(ingredient_tokens & product_tokens) / len(ingredient_tokens)
            if overlap >= 0.75:
                return 0.75
        return 0.0
