"""Unit tests for the SciPy HiGHS recomp-lp optimizer."""

from __future__ import annotations

import json

import pytest
from recomp_lp import build_weekly_groceries, main, optimize_day


def test_standard_veg_day_hits_macros_without_chicken() -> None:
    plan = optimize_day(day="monday", target_kcal=1957, target_protein_g=100)
    assert plan.is_chicken_day is False
    assert all(f.id != "chicken_breast" for f in plan.foods)
    assert abs(plan.total_kcal - 1957) <= 60  # within ~3% after 5g practical rounding
    assert plan.total_protein_g >= 98.0


def test_wednesday_and_sunday_include_chicken_breast() -> None:
    for day in ("wednesday", "sunday"):
        plan = optimize_day(day=day, target_kcal=1957, target_protein_g=100)
        assert plan.is_chicken_day is True
        chicken = [f for f in plan.foods if f.id == "chicken_breast"]
        assert len(chicken) == 1
        assert chicken[0].grams >= 150
        assert abs(plan.total_kcal - 1957) <= 60
        assert plan.total_protein_g >= 98.0


def test_run_day_refuel_increases_calories() -> None:
    base = optimize_day(day="tuesday", target_kcal=1957, target_protein_g=100, run_day=False)
    refuel = optimize_day(day="tuesday", target_kcal=1957, target_protein_g=100, run_day=True)
    assert refuel.target_kcal == pytest.approx(base.target_kcal + 250)
    assert refuel.total_kcal > base.total_kcal + 180


def test_induction_only_excludes_air_fryer_items() -> None:
    plan = optimize_day(
        day="wednesday",
        allowed_appliances=("induction", "no_cook"),
    )
    assert all(f.appliance != "air_fryer" for f in plan.foods)
    assert plan.total_protein_g >= 95.0


def test_locked_and_excluded_items_respected() -> None:
    plan = optimize_day(
        day="thursday",
        locked_grams={"soya_chunks": 60},
        excluded_ids={"peanut_butter"},
    )
    soya = [f for f in plan.foods if f.id == "soya_chunks"]
    assert soya and soya[0].grams == 60
    assert all(f.id != "peanut_butter" for f in plan.foods)


def test_weekly_groceries_aggregation_and_cli_json(capsys: pytest.CaptureFixture[str]) -> None:
    groceries = build_weekly_groceries()
    assert "chicken_breast" in groceries
    assert float(groceries["chicken_breast"]["grams"]) >= 300.0
    assert main(["--day", "sunday", "--json"]) == 0
    captured = json.loads(capsys.readouterr().out)
    assert captured["day"] == "sunday"
    assert captured["is_chicken_day"] is True
