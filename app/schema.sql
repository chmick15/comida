PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS profile (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  first_name TEXT,
  birth_date TEXT,
  age_years INTEGER CHECK (age_years IS NULL OR age_years BETWEEN 0 AND 120),
  sex TEXT CHECK (sex IS NULL OR sex IN ('female', 'male', 'other')),
  height_cm REAL CHECK (height_cm IS NULL OR height_cm > 0),
  weight_kg REAL CHECK (weight_kg IS NULL OR weight_kg > 0),
  general_preferences TEXT,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS nutrition_settings (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  activity_factor REAL CHECK (activity_factor IS NULL OR activity_factor BETWEEN 1.0 AND 2.5),
  goal TEXT CHECK (goal IS NULL OR goal IN ('maintain', 'lose', 'gain')),
  calorie_adjustment_pct REAL CHECK (calorie_adjustment_pct IS NULL OR calorie_adjustment_pct BETWEEN -50 AND 50),
  manual_calories INTEGER CHECK (manual_calories IS NULL OR manual_calories > 0),
  protein_pct REAL CHECK (protein_pct IS NULL OR protein_pct BETWEEN 0 AND 100),
  carbs_pct REAL CHECK (carbs_pct IS NULL OR carbs_pct BETWEEN 0 AND 100),
  fat_pct REAL CHECK (fat_pct IS NULL OR fat_pct BETWEEN 0 AND 100),
  manual_protein_g REAL CHECK (manual_protein_g IS NULL OR manual_protein_g >= 0),
  manual_carbs_g REAL CHECK (manual_carbs_g IS NULL OR manual_carbs_g >= 0),
  manual_fat_g REAL CHECK (manual_fat_g IS NULL OR manual_fat_g >= 0),
  weekly_budget_min REAL NOT NULL DEFAULT 40 CHECK (weekly_budget_min >= 0),
  weekly_budget_max REAL NOT NULL DEFAULT 45 CHECK (weekly_budget_max >= weekly_budget_min),
  auto_deduct_stock INTEGER NOT NULL DEFAULT 1 CHECK (auto_deduct_stock IN (0, 1)),
  postal_code TEXT
);

CREATE TABLE IF NOT EXISTS sport_settings (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  level TEXT CHECK (level IS NULL OR level IN ('beginner', 'intermediate', 'advanced')),
  days_per_week INTEGER NOT NULL DEFAULT 3 CHECK (days_per_week BETWEEN 3 AND 4),
  session_minutes INTEGER NOT NULL DEFAULT 45 CHECK (session_minutes BETWEEN 20 AND 120),
  program_weeks INTEGER NOT NULL DEFAULT 12 CHECK (program_weeks BETWEEN 4 AND 52),
  organization TEXT NOT NULL DEFAULT 'full_body' CHECK (organization IN ('full_body', 'upper_lower')),
  total_kit_kg REAL NOT NULL DEFAULT 20 CHECK (total_kit_kg > 0),
  progression_increment_kg REAL CHECK (progression_increment_kg IS NULL OR progression_increment_kg > 0)
);

CREATE TABLE IF NOT EXISTS app_meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  key TEXT UNIQUE,
  kind TEXT NOT NULL,
  name TEXT NOT NULL,
  url TEXT NOT NULL,
  license TEXT,
  author TEXT,
  consulted_on TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('verified', 'partial', 'estimated', 'unverified', 'obsolete', 'unavailable')),
  notes TEXT
);

CREATE TABLE IF NOT EXISTS foods (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  category TEXT,
  unit TEXT NOT NULL DEFAULT 'g' CHECK (unit IN ('g', 'kg', 'ml', 'l', 'unit')),
  excluded INTEGER NOT NULL DEFAULT 0 CHECK (excluded IN (0, 1)),
  exclusion_reason TEXT,
  calories_kcal REAL CHECK (calories_kcal IS NULL OR calories_kcal >= 0),
  protein_g REAL CHECK (protein_g IS NULL OR protein_g >= 0),
  carbs_g REAL CHECK (carbs_g IS NULL OR carbs_g >= 0),
  fat_g REAL CHECK (fat_g IS NULL OR fat_g >= 0),
  nutrient_basis_qty REAL NOT NULL DEFAULT 100 CHECK (nutrient_basis_qty > 0),
  nutrient_basis_unit TEXT NOT NULL DEFAULT 'g' CHECK (nutrient_basis_unit IN ('g', 'kg', 'ml', 'l', 'unit')),
  source_id INTEGER REFERENCES sources(id),
  status TEXT NOT NULL DEFAULT 'unverified' CHECK (status IN ('verified', 'partial', 'estimated', 'unverified', 'obsolete', 'unavailable')),
  notes TEXT,
  image_url TEXT,
  image_source_url TEXT,
  image_license TEXT,
  image_consulted_on TEXT,
  image_status TEXT CHECK (image_status IS NULL OR image_status IN ('verified', 'partial', 'estimated', 'unverified', 'obsolete', 'unavailable')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS recipes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  category TEXT,
  portions INTEGER NOT NULL DEFAULT 1 CHECK (portions > 0),
  prep_minutes INTEGER CHECK (prep_minutes IS NULL OR prep_minutes >= 0),
  difficulty TEXT CHECK (difficulty IS NULL OR difficulty IN ('easy', 'medium', 'hard')),
  instructions TEXT,
  conservation TEXT,
  substitutions TEXT,
  tips TEXT,
  favorite INTEGER NOT NULL DEFAULT 0 CHECK (favorite IN (0, 1)),
  source_id INTEGER REFERENCES sources(id),
  source_url TEXT,
  consulted_on TEXT,
  adaptations TEXT,
  status TEXT NOT NULL DEFAULT 'unverified' CHECK (status IN ('verified', 'partial', 'estimated', 'unverified', 'obsolete', 'unavailable')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS recipe_ingredients (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
  food_id INTEGER REFERENCES foods(id),
  name TEXT NOT NULL,
  quantity REAL NOT NULL CHECK (quantity > 0),
  unit TEXT NOT NULL CHECK (unit IN ('g', 'kg', 'ml', 'l', 'unit')),
  notes TEXT,
  position INTEGER NOT NULL DEFAULT 0,
  optional INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS recipe_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
  portions INTEGER NOT NULL CHECK (portions > 0),
  action TEXT NOT NULL CHECK (action IN ('prepare', 'menu_validation', 'batch')),
  performed_on TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS inventory_lots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  food_id INTEGER NOT NULL REFERENCES foods(id),
  quantity REAL NOT NULL DEFAULT 0 CHECK (quantity >= 0),
  unit TEXT NOT NULL CHECK (unit IN ('g', 'kg', 'ml', 'l', 'unit')),
  location TEXT NOT NULL CHECK (location IN ('fridge', 'cupboard', 'freezer')),
  purchase_date TEXT,
  expiry_date TEXT,
  purchase_price REAL CHECK (purchase_price IS NULL OR purchase_price >= 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS stock_movements (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  lot_id INTEGER NOT NULL REFERENCES inventory_lots(id) ON DELETE CASCADE,
  recipe_id INTEGER REFERENCES recipes(id),
  movement_type TEXT NOT NULL CHECK (movement_type IN ('purchase', 'consumption', 'adjustment', 'return')),
  quantity_delta REAL NOT NULL,
  note TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS menu_weeks (
  week_start TEXT PRIMARY KEY,
  mode TEXT NOT NULL CHECK (mode IN ('automatic', 'manual', 'semi_automatic', 'free')),
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS menu_slots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  week_start TEXT NOT NULL,
  day_of_week INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
  slot_key TEXT NOT NULL,
  label TEXT NOT NULL,
  time TEXT,
  enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
  UNIQUE (week_start, day_of_week, slot_key)
);

CREATE TABLE IF NOT EXISTS menu_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slot_id INTEGER NOT NULL UNIQUE REFERENCES menu_slots(id) ON DELETE CASCADE,
  recipe_id INTEGER NOT NULL REFERENCES recipes(id),
  portions INTEGER NOT NULL DEFAULT 1 CHECK (portions > 0),
  mode TEXT NOT NULL CHECK (mode IN ('automatic', 'manual', 'semi_automatic', 'free')),
  generated INTEGER NOT NULL DEFAULT 0 CHECK (generated IN (0, 1)),
  validated INTEGER NOT NULL DEFAULT 0 CHECK (validated IN (0, 1)),
  validated_on TEXT,
  UNIQUE (slot_id, recipe_id)
);

CREATE TABLE IF NOT EXISTS prices (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  food_id INTEGER NOT NULL REFERENCES foods(id),
  product_name TEXT NOT NULL,
  brand TEXT,
  format_qty REAL CHECK (format_qty IS NULL OR format_qty > 0),
  format_unit TEXT CHECK (format_unit IS NULL OR format_unit IN ('g', 'kg', 'ml', 'l', 'unit')),
  package_price REAL NOT NULL CHECK (package_price >= 0),
  source_url TEXT NOT NULL,
  consulted_on TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('verified', 'partial', 'estimated', 'unverified', 'obsolete', 'unavailable')),
  currency TEXT NOT NULL DEFAULT 'EUR',
  postal_code TEXT,
  availability TEXT NOT NULL DEFAULT 'unknown' CHECK (availability IN ('available', 'unavailable', 'unknown')),
  promo_price REAL CHECK (promo_price IS NULL OR promo_price >= 0),
  valid_from TEXT,
  valid_to TEXT,
  external_id TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS product_ingredient_matches (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  food_id INTEGER NOT NULL REFERENCES foods(id) ON DELETE CASCADE,
  price_id INTEGER NOT NULL REFERENCES prices(id) ON DELETE CASCADE,
  compatibility REAL NOT NULL DEFAULT 1 CHECK (compatibility BETWEEN 0 AND 1),
  selection TEXT NOT NULL DEFAULT 'auto' CHECK (selection IN ('auto', 'manual', 'rejected')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (food_id, price_id)
);

CREATE TABLE IF NOT EXISTS user_product_preferences (
  food_id INTEGER PRIMARY KEY REFERENCES foods(id) ON DELETE CASCADE,
  preferred_price_id INTEGER REFERENCES prices(id) ON DELETE SET NULL,
  preferred_brand TEXT,
  postal_code TEXT,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS price_calculations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  recipe_id INTEGER REFERENCES recipes(id) ON DELETE CASCADE,
  portions INTEGER NOT NULL,
  food_id INTEGER REFERENCES foods(id) ON DELETE CASCADE,
  price_id INTEGER REFERENCES prices(id) ON DELETE SET NULL,
  unit TEXT NOT NULL,
  needed_qty REAL NOT NULL,
  stock_qty REAL NOT NULL,
  to_buy_qty REAL NOT NULL,
  packages INTEGER,
  consumed_cost REAL,
  basket_cost REAL,
  remaining_qty REAL,
  calculated_on TEXT NOT NULL,
  payload TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shopping_lists (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  week_start TEXT NOT NULL,
  total_cost REAL,
  status TEXT NOT NULL DEFAULT 'draft',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS shopping_list_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  list_id INTEGER NOT NULL REFERENCES shopping_lists(id) ON DELETE CASCADE,
  food_id INTEGER REFERENCES foods(id) ON DELETE SET NULL,
  price_id INTEGER REFERENCES prices(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  unit TEXT NOT NULL,
  needed_qty REAL NOT NULL,
  stock_qty REAL NOT NULL,
  to_buy_qty REAL NOT NULL,
  packages INTEGER,
  estimated_cost REAL,
  checked INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS shopping_checks (
  week_start TEXT NOT NULL,
  food_id INTEGER NOT NULL REFERENCES foods(id),
  checked INTEGER NOT NULL DEFAULT 0 CHECK (checked IN (0, 1)),
  PRIMARY KEY (week_start, food_id)
);

CREATE TABLE IF NOT EXISTS batch_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  session_date TEXT NOT NULL,
  available_minutes INTEGER NOT NULL CHECK (available_minutes > 0),
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS batch_session_recipes (
  session_id INTEGER NOT NULL REFERENCES batch_sessions(id) ON DELETE CASCADE,
  recipe_id INTEGER NOT NULL REFERENCES recipes(id),
  portions INTEGER NOT NULL DEFAULT 1 CHECK (portions > 0),
  PRIMARY KEY (session_id, recipe_id)
);

CREATE TABLE IF NOT EXISTS sport_equipment (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('barbell', 'dumbbell', 'kettlebell', 'plate', 'pull-up-bar', 'bodyweight')),
  unit_weight_kg REAL CHECK (unit_weight_kg IS NULL OR unit_weight_kg >= 0),
  quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
  notes TEXT,
  assembly_kinds TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS exercises (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  external_id TEXT UNIQUE,
  name TEXT NOT NULL,
  force TEXT,
  level TEXT CHECK (level IS NULL OR level IN ('beginner', 'intermediate', 'advanced')),
  mechanic TEXT,
  equipment TEXT NOT NULL DEFAULT 'bodyweight',
  primary_muscles TEXT NOT NULL DEFAULT '[]',
  secondary_muscles TEXT NOT NULL DEFAULT '[]',
  instructions TEXT NOT NULL DEFAULT '[]',
  common_errors TEXT NOT NULL DEFAULT '[]',
  easier_variants TEXT NOT NULL DEFAULT '[]',
  harder_variants TEXT NOT NULL DEFAULT '[]',
  category TEXT,
  tempo TEXT,
  rest_seconds INTEGER CHECK (rest_seconds IS NULL OR rest_seconds >= 0),
  source_id INTEGER REFERENCES sources(id),
  status TEXT NOT NULL DEFAULT 'unverified' CHECK (status IN ('verified', 'partial', 'estimated', 'unverified', 'obsolete', 'unavailable')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS exercise_media (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('image', 'gif', 'video')),
  path TEXT,
  url TEXT,
  license TEXT,
  source_url TEXT,
  attribution TEXT,
  status TEXT NOT NULL DEFAULT 'unverified',
  frame_order INTEGER NOT NULL DEFAULT 0,
  UNIQUE (exercise_id, path, frame_order)
);

CREATE TABLE IF NOT EXISTS programs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  organization TEXT NOT NULL CHECK (organization IN ('full_body', 'upper_lower')),
  weeks INTEGER NOT NULL CHECK (weeks BETWEEN 4 AND 52),
  days_per_week INTEGER NOT NULL CHECK (days_per_week BETWEEN 3 AND 4),
  session_minutes INTEGER NOT NULL CHECK (session_minutes BETWEEN 20 AND 120),
  level TEXT CHECK (level IS NULL OR level IN ('beginner', 'intermediate', 'advanced')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS program_days (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
  week_number INTEGER NOT NULL CHECK (week_number >= 1),
  day_index INTEGER NOT NULL CHECK (day_index >= 0),
  day_of_week INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6),
  name TEXT NOT NULL,
  duration_minutes INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS program_exercises (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  day_id INTEGER NOT NULL REFERENCES program_days(id) ON DELETE CASCADE,
  exercise_id INTEGER NOT NULL REFERENCES exercises(id),
  position INTEGER NOT NULL,
  sets INTEGER NOT NULL CHECK (sets > 0),
  reps_min INTEGER NOT NULL CHECK (reps_min > 0),
  reps_max INTEGER NOT NULL CHECK (reps_max >= reps_min),
  rest_seconds INTEGER CHECK (rest_seconds IS NULL OR rest_seconds >= 0),
  tempo TEXT,
  load_kg REAL CHECK (load_kg IS NULL OR load_kg >= 0),
  notes TEXT
);

CREATE TABLE IF NOT EXISTS workouts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  program_day_id INTEGER REFERENCES program_days(id),
  started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  finished_at TEXT,
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'finished', 'interrupted')),
  notes TEXT
);

CREATE TABLE IF NOT EXISTS workout_sets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  workout_id INTEGER NOT NULL REFERENCES workouts(id) ON DELETE CASCADE,
  program_exercise_id INTEGER REFERENCES program_exercises(id),
  exercise_id INTEGER NOT NULL REFERENCES exercises(id),
  set_number INTEGER NOT NULL CHECK (set_number > 0),
  prescribed_reps INTEGER,
  actual_reps INTEGER NOT NULL CHECK (actual_reps >= 0),
  weight_kg REAL NOT NULL DEFAULT 0 CHECK (weight_kg >= 0),
  rpe REAL CHECK (rpe IS NULL OR rpe BETWEEN 1 AND 10),
  quality INTEGER CHECK (quality IS NULL OR quality BETWEEN 1 AND 5),
  rest_seconds INTEGER CHECK (rest_seconds IS NULL OR rest_seconds >= 0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS body_metrics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  measured_on TEXT NOT NULL,
  weight_kg REAL CHECK (weight_kg IS NULL OR weight_kg > 0),
  waist_cm REAL CHECK (waist_cm IS NULL OR waist_cm > 0),
  chest_cm REAL CHECK (chest_cm IS NULL OR chest_cm > 0),
  hips_cm REAL CHECK (hips_cm IS NULL OR hips_cm > 0),
  arm_cm REAL CHECK (arm_cm IS NULL OR arm_cm > 0),
  thigh_cm REAL CHECK (thigh_cm IS NULL OR thigh_cm > 0),
  notes TEXT
);

CREATE TABLE IF NOT EXISTS body_photos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  metric_id INTEGER REFERENCES body_metrics(id) ON DELETE SET NULL,
  path TEXT NOT NULL,
  taken_on TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS backups (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  filename TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  size_bytes INTEGER NOT NULL,
  sha256 TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('created', 'verified', 'failed', 'restored')),
  verified_at TEXT
);
