"""Tests for the power analysis, test analysis and decision rule."""

import numpy as np
import pandas as pd
import pytest

from src.experiment import (
    analyze_test, decide, detectable_drop, months_to_enroll, sample_size_per_arm,
    ship_chances, simulate_test,
)


def test_sample_size_matches_textbook_value():
    # 50% vs 40% at alpha 0.05 and power 0.8 needs about 388 per arm
    assert sample_size_per_arm(0.5, 0.10, 0.05, 0.8) == pytest.approx(388, abs=3)


def test_smaller_effects_need_more_customers():
    sizes = [sample_size_per_arm(0.6, mde, 0.05, 0.8) for mde in (0.03, 0.05, 0.10)]
    assert sizes == sorted(sizes, reverse=True)


def test_detectable_drop_reverses_sample_size():
    per_arm = sample_size_per_arm(0.6, 0.08, 0.05, 0.8)
    assert detectable_drop(0.6, per_arm, 0.05, 0.8) == pytest.approx(0.08, abs=0.0005)


def test_planned_power_is_reached_in_simulation():
    per_arm = sample_size_per_arm(0.6, 0.10, 0.05, 0.8)
    none, planned = ship_chances(0.6, [0.0, 0.10], per_arm, 0.0, 0.05, seed=1)
    assert none["chance_significant"] == pytest.approx(0.025, abs=0.005)  # offer side only
    assert planned["chance_significant"] == pytest.approx(0.80, abs=0.02)


def test_months_to_enroll():
    assert months_to_enroll(needed=700, available_now=1000, new_per_month=50) == 1
    assert months_to_enroll(needed=1101, available_now=1000, new_per_month=50) == 4


def test_analyze_test_by_hand():
    result = analyze_test(60, 100, 40, 100, alpha=0.05)
    assert result["drop"] == pytest.approx(0.20)
    assert result["drop_ci_low"] < 0.20 < result["drop_ci_high"]
    assert result["p_value"] == pytest.approx(0.00468, abs=0.0001)


def test_decision_rule():
    assert decide(0.12, 0.001, break_even_drop=0.10, alpha=0.05).startswith("ship")
    assert "not enough" in decide(0.08, 0.001, break_even_drop=0.10, alpha=0.05)
    assert "no reliable" in decide(0.12, 0.20, break_even_drop=0.10, alpha=0.05)
    assert "no reliable" in decide(-0.12, 0.001, break_even_drop=0.10, alpha=0.05)


def test_simulated_test_applies_the_save_rate():
    segment = pd.DataFrame({"churned": np.array([True] * 6 + [False] * 4)})
    counts = simulate_test(segment, per_arm=100_000, save_rate=0.2, seed=0)
    assert counts["control_churned"] / 100_000 == pytest.approx(0.60, abs=0.01)
    assert counts["offer_churned"] / 100_000 == pytest.approx(0.48, abs=0.01)
