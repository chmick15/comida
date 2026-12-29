from datetime import date
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator

Status = Literal["verified", "partial", "estimated", "unverified", "obsolete", "unavailable"]
Unit = Literal["g", "kg", "ml", "l", "unit"]


class ComidaModel(BaseModel):
    @field_validator("source_url", "url", "image_url", "image_source_url", check_fields=False)
    @classmethod
    def validate_http_url(cls, value: str | None) -> str | None:
        if value is None:
            return value
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Une URL HTTP ou HTTPS est requise")
        return value


class ProfileIn(ComidaModel):
    first_name: str | None = None
    birth_date: str | None = None
    age_years: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["female", "male", "other"] | None = None
    height_cm: float | None = Field(default=None, gt=0)
    weight_kg: float | None = Field(default=None, gt=0)
    general_preferences: str | None = None


class NutritionSettingsIn(ComidaModel):
    activity_factor: float | None = Field(default=None, ge=1, le=2.5)
    goal: Literal["maintain", "lose", "gain"] | None = None
    calorie_adjustment_pct: float | None = Field(default=None, ge=-50, le=50)
    manual_calories: int | None = Field(default=None, gt=0)
    protein_pct: float | None = Field(default=None, ge=0, le=100)
    carbs_pct: float | None = Field(default=None, ge=0, le=100)
    fat_pct: float | None = Field(default=None, ge=0, le=100)
    manual_protein_g: float | None = Field(default=None, ge=0)
    manual_carbs_g: float | None = Field(default=None, ge=0)
    manual_fat_g: float | None = Field(default=None, ge=0)
    weekly_budget_min: float = Field(default=40, ge=0)
    weekly_budget_max: float = Field(default=45, ge=0)
    auto_deduct_stock: bool = True
    postal_code: str | None = None

    def validate(self) -> None:
        if self.weekly_budget_max < self.weekly_budget_min:
            raise ValueError("Le budget maximal doit être supérieur ou égal au budget minimal")
        percentages = [self.protein_pct, self.carbs_pct, self.fat_pct]
        if all(value is not None for value in percentages) and abs(sum(percentages) - 100) > 0.01:
            raise ValueError("Les pourcentages des macronutriments doivent totaliser 100")


class SportSettingsIn(ComidaModel):
    level: Literal["beginner", "intermediate", "advanced"] | None = None
    days_per_week: int = Field(default=3, ge=3, le=4)
    session_minutes: int = Field(default=45, ge=20, le=120)
    program_weeks: int = Field(default=12, ge=4, le=52)
    organization: Literal["full_body", "upper_lower"] = "full_body"
    total_kit_kg: float = Field(default=20, gt=0)
    progression_increment_kg: float | None = Field(default=None, gt=0)


class FoodIn(ComidaModel):
    name: str = Field(min_length=1)
    category: str | None = None
    unit: Unit = "g"
    excluded: bool = False
    exclusion_reason: str | None = None
    calories_kcal: float | None = Field(default=None, ge=0)
    protein_g: float | None = Field(default=None, ge=0)
    carbs_g: float | None = Field(default=None, ge=0)
    fat_g: float | None = Field(default=None, ge=0)
    nutrient_basis_qty: float = Field(default=100, gt=0)
    nutrient_basis_unit: Unit = "g"
    source_id: int | None = None
    status: Status = "unverified"
    notes: str | None = None
    image_url: str | None = None
    image_source_url: str | None = None
    image_license: str | None = None
    image_consulted_on: str | None = None
    image_status: Status | None = None

    def validate_image(self) -> None:
        image_fields = (self.image_source_url, self.image_license, self.image_consulted_on, self.image_status)
        if not self.image_url:
            if any(value is not None for value in image_fields):
                raise ValueError("Une URL image est requise avec les autres informations image")
            return
        if not self.image_consulted_on:
            raise ValueError("La date de consultation de l’image est requise")
        try:
            date.fromisoformat(self.image_consulted_on)
        except ValueError as error:
            raise ValueError("image_consulted_on doit être une date ISO") from error
        if self.image_status is None:
            self.image_status = "unverified"
        if self.image_status in {"verified", "partial"} and not self.image_license:
            raise ValueError("La licence de l’image est requise pour un statut verified ou partial")


class IngredientIn(ComidaModel):
    food_id: int | None = None
    name: str = Field(min_length=1)
    quantity: float = Field(gt=0)
    unit: Unit
    notes: str | None = None
    position: int = 0
    optional: bool = False


class RecipeIn(ComidaModel):
    name: str = Field(min_length=1)
    category: str | None = None
    portions: int = Field(default=1, gt=0)
    prep_minutes: int | None = Field(default=None, ge=0)
    difficulty: Literal["easy", "medium", "hard"] | None = None
    instructions: str | None = None
    conservation: str | None = None
    substitutions: str | None = None
    tips: str | None = None
    favorite: bool = False
    source_id: int | None = None
    source_url: str | None = None
    consulted_on: str | None = None
    adaptations: str | None = None
    status: Status = "unverified"
    ingredients: list[IngredientIn] = []


class LotIn(ComidaModel):
    food_id: int
    quantity: float = Field(ge=0)
    unit: Unit
    location: Literal["fridge", "cupboard", "freezer"]
    purchase_date: str | None = None
    expiry_date: str | None = None
    purchase_price: float | None = Field(default=None, ge=0)


class MovementIn(ComidaModel):
    movement_type: Literal["purchase", "consumption", "adjustment", "return"]
    quantity_delta: float
    note: str | None = None
    recipe_id: int | None = None

    def validate(self) -> None:
        if self.quantity_delta == 0:
            raise ValueError("Le delta de quantité ne peut pas être nul")


class PrepareIn(ComidaModel):
    portions: int = Field(default=1, gt=0)


class MenuWeekIn(ComidaModel):
    week_start: str
    mode: Literal["automatic", "manual", "semi_automatic", "free"]


class MenuSlotIn(ComidaModel):
    day_of_week: int = Field(ge=0, le=6)
    slot_key: str = Field(min_length=1)
    label: str = Field(min_length=1)
    time: str | None = None
    enabled: bool = True


class MenuItemIn(ComidaModel):
    recipe_id: int
    portions: int = Field(default=1, gt=0)


class PriceIn(ComidaModel):
    food_id: int
    product_name: str = Field(min_length=1)
    brand: str | None = None
    format_qty: float | None = Field(default=None, gt=0)
    format_unit: Unit | None = None
    package_price: float = Field(ge=0)
    source_url: str = Field(min_length=1)
    consulted_on: str
    status: Status
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    postal_code: str | None = None
    availability: Literal["available", "unavailable", "unknown"] = "unknown"
    promo_price: float | None = Field(default=None, ge=0)
    valid_from: str | None = None
    valid_to: str | None = None
    external_id: str | None = None

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()

    def validate_dates(self) -> None:
        for field in ("consulted_on", "valid_from", "valid_to"):
            value = getattr(self, field)
            if value is not None:
                try:
                    date.fromisoformat(value)
                except ValueError as error:
                    raise ValueError(f"{field} doit être une date ISO") from error
        if self.valid_from and self.valid_to and self.valid_from > self.valid_to:
            raise ValueError("valid_from doit précéder valid_to")


class PreferredPriceIn(ComidaModel):
    price_id: int | None = None


class CostRequestIn(ComidaModel):
    portions: int | None = Field(default=None, gt=0)


class BatchSessionIn(ComidaModel):
    session_date: str
    available_minutes: int = Field(gt=0)
    notes: str | None = None
    recipe_ids: list[int] = []
    portions: int = Field(default=1, gt=0)


class EquipmentIn(ComidaModel):
    name: str = Field(min_length=1)
    kind: Literal["barbell", "dumbbell", "kettlebell", "plate", "pull-up-bar", "bodyweight"]
    unit_weight_kg: float | None = Field(default=None, ge=0)
    quantity: int = Field(default=1, gt=0)
    notes: str | None = None
    assembly_kinds: list[str] = []


class ExerciseIn(ComidaModel):
    external_id: str | None = None
    name: str = Field(min_length=1)
    force: str | None = None
    level: Literal["beginner", "intermediate", "advanced"] | None = None
    mechanic: str | None = None
    equipment: str = "bodyweight"
    primary_muscles: list[str] = []
    secondary_muscles: list[str] = []
    instructions: list[str] = []
    common_errors: list[str] = []
    easier_variants: list[str] = []
    harder_variants: list[str] = []
    category: str | None = None
    tempo: str | None = None
    rest_seconds: int | None = Field(default=None, ge=0)
    source_id: int | None = None
    status: Status = "unverified"


class ProgramIn(ComidaModel):
    name: str = Field(min_length=1)
    organization: Literal["full_body", "upper_lower"]
    weeks: int = Field(ge=4, le=52)
    days_per_week: int = Field(ge=3, le=4)
    session_minutes: int = Field(ge=20, le=120)
    level: Literal["beginner", "intermediate", "advanced"] | None = None


class WorkoutCreate(ComidaModel):
    program_day_id: int | None = None
    notes: str | None = None


class SetIn(ComidaModel):
    program_exercise_id: int | None = None
    exercise_id: int
    set_number: int = Field(gt=0)
    prescribed_reps: int | None = Field(default=None, gt=0)
    actual_reps: int = Field(ge=0)
    weight_kg: float = Field(default=0, ge=0)
    rpe: float | None = Field(default=None, ge=1, le=10)
    quality: int | None = Field(default=None, ge=1, le=5)
    rest_seconds: int | None = Field(default=None, ge=0)


class MetricsIn(ComidaModel):
    measured_on: str
    weight_kg: float | None = Field(default=None, gt=0)
    waist_cm: float | None = Field(default=None, gt=0)
    chest_cm: float | None = Field(default=None, gt=0)
    hips_cm: float | None = Field(default=None, gt=0)
    arm_cm: float | None = Field(default=None, gt=0)
    thigh_cm: float | None = Field(default=None, gt=0)
    notes: str | None = None


class SourceIn(ComidaModel):
    kind: str = Field(min_length=1)
    name: str = Field(min_length=1)
    url: str = Field(min_length=1)
    license: str | None = None
    author: str | None = None
    consulted_on: str
    status: Status
    notes: str | None = None


class PinIn(ComidaModel):
    pin: str = Field(min_length=4, max_length=32)
