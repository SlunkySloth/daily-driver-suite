"""SciPy HiGHS Linear-Programming Meal Optimizer for Induction + Air-Fryer Recomp.

Tailored for a ~1,957 kcal / >=100g protein body-recomposition protocol using
an induction stove, air fryer, and fixed weekly ingredient rotation
(eggs, soya chunks, milk, air-fried paneer, and chicken on Wednesdays & Sundays).
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass

import numpy as np
from scipy.optimize import linprog

DAYS_OF_WEEK = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
DEFAULT_CHICKEN_DAYS = frozenset({"wednesday", "sunday"})


@dataclass(frozen=True)
class PantryItem:
    id: str
    name: str
    kcal_per_100g: float
    protein_per_100g: float
    carbs_per_100g: float
    fat_per_100g: float
    cost_inr_per_100g: float
    appliance: str  # "induction" | "air_fryer" | "no_cook"
    meal_slot: str  # "breakfast" | "lunch" | "workout" | "dinner"
    prep_tip: str
    min_g: float
    max_g: float
    chicken_only_day: bool = False
    veg_priority_max_g: float | None = None


DEFAULT_PANTRY: tuple[PantryItem, ...] = (
    PantryItem(
        id="whole_eggs",
        name="Whole Eggs (boiled / bhurji)",
        kcal_per_100g=143,
        protein_per_100g=12.6,
        carbs_per_100g=0.7,
        fat_per_100g=9.5,
        cost_inr_per_100g=14.0,
        appliance="induction",
        meal_slot="breakfast",
        prep_tip="Hard-boil 10 min on induction (800W) or quick scramble.",
        min_g=100,
        max_g=200,
    ),
    PantryItem(
        id="egg_whites",
        name="Egg Whites (extra)",
        kcal_per_100g=52,
        protein_per_100g=10.9,
        carbs_per_100g=0.7,
        fat_per_100g=0.2,
        cost_inr_per_100g=18.0,
        appliance="induction",
        meal_slot="breakfast",
        prep_tip="Add to breakfast bhurji or omelette for lean protein.",
        min_g=0,
        max_g=150,
    ),
    PantryItem(
        id="toned_milk",
        name="Toned Milk",
        kcal_per_100g=58,
        protein_per_100g=3.1,
        carbs_per_100g=4.8,
        fat_per_100g=3.0,
        cost_inr_per_100g=6.0,
        appliance="no_cook",
        meal_slot="breakfast",
        prep_tip="Mix with rolled oats or have warm post-workout.",
        min_g=200,
        max_g=500,
    ),
    PantryItem(
        id="rolled_oats",
        name="Rolled Oats",
        kcal_per_100g=379,
        protein_per_100g=13.2,
        carbs_per_100g=67.7,
        fat_per_100g=6.5,
        cost_inr_per_100g=18.0,
        appliance="induction",
        meal_slot="breakfast",
        prep_tip="Simmer 5 min on induction with toned milk + pinch of cinnamon.",
        min_g=40,
        max_g=100,
    ),
    PantryItem(
        id="banana",
        name="Banana",
        kcal_per_100g=89,
        protein_per_100g=1.1,
        carbs_per_100g=22.8,
        fat_per_100g=0.3,
        cost_inr_per_100g=7.0,
        appliance="no_cook",
        meal_slot="workout",
        prep_tip="Pre-run / pre-workout quick carbs, zero prep.",
        min_g=0,
        max_g=150,
    ),
    PantryItem(
        id="soya_chunks",
        name="Soya Chunks (dry weight)",
        kcal_per_100g=345,
        protein_per_100g=52.0,
        carbs_per_100g=33.0,
        fat_per_100g=0.5,
        cost_inr_per_100g=15.0,
        appliance="induction",
        meal_slot="lunch",
        prep_tip="Boil 6 min on induction, squeeze dry, stir-fry with spices or toss in air fryer 8 min @ 180°C.",
        min_g=25,
        max_g=75,
    ),
    PantryItem(
        id="white_rice",
        name="White Rice (raw weight)",
        kcal_per_100g=360,
        protein_per_100g=6.8,
        carbs_per_100g=79.0,
        fat_per_100g=0.6,
        cost_inr_per_100g=7.5,
        appliance="induction",
        meal_slot="lunch",
        prep_tip="Cook 1:2 water ratio on induction (12 min covered).",
        min_g=50,
        max_g=180,
    ),
    PantryItem(
        id="moong_dal",
        name="Yellow Moong Dal (raw)",
        kcal_per_100g=347,
        protein_per_100g=24.0,
        carbs_per_100g=59.9,
        fat_per_100g=1.2,
        cost_inr_per_100g=14.0,
        appliance="induction",
        meal_slot="lunch",
        prep_tip="Pressure cook 2 whistles on induction with haldi + jeera.",
        min_g=0,
        max_g=70,
    ),
    PantryItem(
        id="curd",
        name="Low-Fat Curd / Dahi",
        kcal_per_100g=61,
        protein_per_100g=3.5,
        carbs_per_100g=4.7,
        fat_per_100g=3.3,
        cost_inr_per_100g=9.0,
        appliance="no_cook",
        meal_slot="lunch",
        prep_tip="Pair with lunch rice/dal or use as air-fryer tikka marinade.",
        min_g=50,
        max_g=200,
    ),
    PantryItem(
        id="paneer",
        name="Air-Fried Paneer (low-fat / malai)",
        kcal_per_100g=265,
        protein_per_100g=18.3,
        carbs_per_100g=1.2,
        fat_per_100g=20.8,
        cost_inr_per_100g=44.0,
        appliance="air_fryer",
        meal_slot="dinner",
        prep_tip="Cube, coat with curd + tikka masala, air fry 12 min @ 190°C (shake halfway).",
        min_g=0,
        max_g=160,
    ),
    PantryItem(
        id="chicken_breast",
        name="Air-Fried Chicken Breast (raw)",
        kcal_per_100g=165,
        protein_per_100g=31.0,
        carbs_per_100g=0.0,
        fat_per_100g=3.6,
        cost_inr_per_100g=34.0,
        appliance="air_fryer",
        meal_slot="dinner",
        prep_tip="Marinate 15 min (curd, garlic, chili, lemon), air fry 14 min @ 195°C.",
        min_g=150,
        max_g=260,
        chicken_only_day=True,
    ),
    PantryItem(
        id="atta_roti",
        name="Whole-Wheat Atta (for rotis)",
        kcal_per_100g=341,
        protein_per_100g=12.1,
        carbs_per_100g=69.4,
        fat_per_100g=1.7,
        cost_inr_per_100g=5.5,
        appliance="induction",
        meal_slot="dinner",
        prep_tip="2–3 rotis on induction tawa (60–90g atta).",
        min_g=0,
        max_g=120,
    ),
    PantryItem(
        id="peanut_butter",
        name="Natural Peanut Butter",
        kcal_per_100g=588,
        protein_per_100g=25.0,
        carbs_per_100g=20.0,
        fat_per_100g=50.0,
        cost_inr_per_100g=42.0,
        appliance="no_cook",
        meal_slot="workout",
        prep_tip="Stir into oats or pair with banana post-run.",
        min_g=0,
        max_g=25,
    ),
    PantryItem(
        id="cooking_oil",
        name="Cooking Oil / Ghee",
        kcal_per_100g=884,
        protein_per_100g=0.0,
        carbs_per_100g=0.0,
        fat_per_100g=100.0,
        cost_inr_per_100g=18.0,
        appliance="induction",
        meal_slot="dinner",
        prep_tip="Measure with teaspoon (~5g) for sautéing & air-fryer brush.",
        min_g=5,
        max_g=15,
    ),
)


@dataclass
class PlannedFood:
    id: str
    name: str
    grams: float
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    cost_inr: float
    appliance: str
    meal_slot: str
    prep_tip: str


@dataclass
class DailyPlan:
    day: str
    is_chicken_day: bool
    is_run_day: bool
    target_kcal: float
    target_protein_g: float
    total_kcal: float
    total_protein_g: float
    total_carbs_g: float
    total_fat_g: float
    total_cost_inr: float
    foods: list[PlannedFood]
    solver_status: str


def optimize_day(
    day: str = "monday",
    target_kcal: float = 1957.0,
    target_protein_g: float = 100.0,
    run_day: bool = False,
    chicken_days: Sequence[str] = tuple(DEFAULT_CHICKEN_DAYS),
    allowed_appliances: Sequence[str] = ("induction", "air_fryer", "no_cook"),
    pantry: Sequence[PantryItem] = DEFAULT_PANTRY,
    locked_grams: dict[str, float] | None = None,
    excluded_ids: set[str] | None = None,
) -> DailyPlan:
    """Solve an exact linear program via SciPy HiGHS for one day's meal weights."""
    day_norm = day.strip().lower()
    if day_norm not in DAYS_OF_WEEK:
        raise ValueError(f"Unknown day '{day}'. Expected one of {DAYS_OF_WEEK}.")

    chicken_set = {d.strip().lower() for d in chicken_days}
    is_chicken_day = day_norm in chicken_set
    allowed_set = {a.strip().lower() for a in allowed_appliances}
    locked = locked_grams or {}
    excluded = excluded_ids or set()

    eff_kcal = target_kcal + (250.0 if run_day else 0.0)
    eff_protein = target_protein_g

    n = len(pantry)
    # Variables: x_0..x_{n-1} (in units of 100g),
    # plus slacks: [kcal_over, kcal_under, prot_under, prot_over_soft, fat_under, fat_over]
    num_slacks = 6
    c = np.zeros(n + num_slacks, dtype=float)

    for i, item in enumerate(pantry):
        # Gentle cost minimization so LP chooses student-budget-friendly combos
        c[i] = item.cost_inr_per_100g * 0.15

    # Strong penalties on macro target deviations
    c[n + 0] = 6.0   # kcal_over
    c[n + 1] = 6.0   # kcal_under
    c[n + 2] = 65.0  # prot_under (never miss 100g protein!)
    c[n + 3] = 0.6   # prot_over_soft (allow slight surplus gently)
    c[n + 4] = 8.0   # fat_under (<42g)
    c[n + 5] = 4.0   # fat_over (>68g)

    bounds: list[tuple[float, float]] = []
    for item in pantry:
        if item.id in excluded or item.appliance not in allowed_set:
            bounds.append((0.0, 0.0))
            continue
        if item.chicken_only_day and not is_chicken_day:
            bounds.append((0.0, 0.0))
            continue
        if item.id in locked:
            g = max(0.0, float(locked[item.id])) / 100.0
            bounds.append((g, g))
            continue

        lo = item.min_g / 100.0
        hi = item.max_g / 100.0
        # On veg days, give paneer a modest minimum if air fryer is available
        if item.id == "paneer" and not is_chicken_day and "air_fryer" in allowed_set:
            lo = max(lo, 0.75)
        if item.id == "paneer" and is_chicken_day:
            hi = min(hi, 0.80)
        bounds.append((lo, hi))

    # Slack bounds (>= 0)
    bounds.extend([(0.0, None)] * num_slacks)

    # Equality constraint 1: sum(kcal_i * x_i) - kcal_over + kcal_under = eff_kcal
    # Equality constraint 2: sum(prot_i * x_i) + prot_under - prot_over_soft = eff_protein
    A_eq = np.zeros((2, n + num_slacks), dtype=float)
    b_eq = np.array([eff_kcal, eff_protein], dtype=float)
    for i, item in enumerate(pantry):
        A_eq[0, i] = item.kcal_per_100g
        A_eq[1, i] = item.protein_per_100g
    A_eq[0, n + 0] = -1.0
    A_eq[0, n + 1] = 1.0
    A_eq[1, n + 2] = 1.0
    A_eq[1, n + 3] = -1.0

    # Inequality constraints:
    # -sum(fat_i * x_i) - fat_under <= -42.0   (minimum healthy fats ~42g)
    #  sum(fat_i * x_i) - fat_over  <=  68.0   (cap fats ~68g for recomp)
    A_ub = np.zeros((2, n + num_slacks), dtype=float)
    b_ub = np.array([-42.0, 68.0], dtype=float)
    for i, item in enumerate(pantry):
        A_ub[0, i] = -item.fat_per_100g
        A_ub[1, i] = item.fat_per_100g
    A_ub[0, n + 4] = -1.0
    A_ub[1, n + 5] = -1.0

    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not res.success or res.x is None:
        raise RuntimeError(f"LP optimization failed: {res.message}")

    foods: list[PlannedFood] = []
    tot_kcal = tot_p = tot_c = tot_f = tot_cost = 0.0
    for i, item in enumerate(pantry):
        raw_g = float(res.x[i]) * 100.0
        grams = round(raw_g / 5.0) * 5.0  # practical kitchen 5g increments
        if grams < 5.0:
            continue
        factor = grams / 100.0
        kcal = round(item.kcal_per_100g * factor, 1)
        prot = round(item.protein_per_100g * factor, 1)
        carbs = round(item.carbs_per_100g * factor, 1)
        fat = round(item.fat_per_100g * factor, 1)
        cost = round(item.cost_inr_per_100g * factor, 1)
        foods.append(
            PlannedFood(
                id=item.id,
                name=item.name,
                grams=grams,
                kcal=kcal,
                protein_g=prot,
                carbs_g=carbs,
                fat_g=fat,
                cost_inr=cost,
                appliance=item.appliance,
                meal_slot=item.meal_slot,
                prep_tip=item.prep_tip,
            )
        )
        tot_kcal += kcal
        tot_p += prot
        tot_c += carbs
        tot_f += fat
        tot_cost += cost

    return DailyPlan(
        day=day_norm,
        is_chicken_day=is_chicken_day,
        is_run_day=run_day,
        target_kcal=eff_kcal,
        target_protein_g=eff_protein,
        total_kcal=round(tot_kcal, 1),
        total_protein_g=round(tot_p, 1),
        total_carbs_g=round(tot_c, 1),
        total_fat_g=round(tot_f, 1),
        total_cost_inr=round(tot_cost, 1),
        foods=foods,
        solver_status="optimal",
    )


def build_weekly_groceries(
    target_kcal: float = 1957.0,
    target_protein_g: float = 100.0,
    run_days: Sequence[str] = ("tuesday", "thursday", "sunday"),
) -> dict[str, dict[str, float | str]]:
    """Aggregate 7 days of optimized plans into a single weekly grocery list."""
    run_set = {d.lower() for d in run_days}
    totals: dict[str, dict[str, float | str]] = {}
    for day in DAYS_OF_WEEK:
        plan = optimize_day(
            day=day,
            target_kcal=target_kcal,
            target_protein_g=target_protein_g,
            run_day=day in run_set,
        )
        for food in plan.foods:
            entry = totals.setdefault(
                food.id,
                {"name": food.name, "grams": 0.0, "cost_inr": 0.0, "appliance": food.appliance},
            )
            entry["grams"] = round(float(entry["grams"]) + food.grams, 1)
            entry["cost_inr"] = round(float(entry["cost_inr"]) + food.cost_inr, 1)
    return totals


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="recomp-lp",
        description="SciPy HiGHS meal optimizer for induction + air-fryer body recomposition.",
    )
    parser.add_argument("--day", default="monday", choices=DAYS_OF_WEEK)
    parser.add_argument("--kcal", type=float, default=1957.0)
    parser.add_argument("--protein", type=float, default=100.0)
    parser.add_argument("--run-day", action="store_true", help="Add +250 kcal 10K training refuel")
    parser.add_argument("--weekly-groceries", action="store_true", help="Print 7-day grocery totals")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    if args.weekly_groceries:
        groceries = build_weekly_groceries(target_kcal=args.kcal, target_protein_g=args.protein)
        if args.json:
            print(json.dumps(groceries, indent=2))
        else:
            total_inr = sum(float(v["cost_inr"]) for v in groceries.values())
            print(f"\n7-Day Grocery List (Target: {args.kcal:.0f} kcal / {args.protein:.0f}g P)")
            print("-" * 64)
            for item in groceries.values():
                print(f"  {item['name']:<34} {item['grams']:>7.0f} g   ₹{item['cost_inr']:>6.1f}")
            print("-" * 64)
            print(f"  Estimated Weekly Total: ₹{total_inr:.0f}\n")
        return 0

    plan = optimize_day(
        day=args.day,
        target_kcal=args.kcal,
        target_protein_g=args.protein,
        run_day=args.run_day,
    )
    if args.json:
        print(json.dumps(asdict(plan), indent=2))
        return 0

    tag = "CHICKEN DAY" if plan.is_chicken_day else "VEG / EGGS DAY"
    if plan.is_run_day:
        tag += " + 10K RUN REFUEL"
    print(f"\nRecomp LP Plan — {plan.day.title()} ({tag})")
    print(
        f"Totals: {plan.total_kcal:.0f}/{plan.target_kcal:.0f} kcal | "
        f"P {plan.total_protein_g:.1f}g | C {plan.total_carbs_g:.1f}g | "
        f"F {plan.total_fat_g:.1f}g | ₹{plan.total_cost_inr:.0f}/day"
    )
    print("-" * 78)
    for slot in ("breakfast", "lunch", "workout", "dinner"):
        slot_foods = [f for f in plan.foods if f.meal_slot == slot]
        if not slot_foods:
            continue
        print(f"[{slot.upper()}]")
        for f in slot_foods:
            print(
                f"  {f.name:<34} {f.grams:>5.0f}g | {f.kcal:>5.0f} kcal | "
                f"P {f.protein_g:>4.1f}g | [{f.appliance}]"
            )
    print("-" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
