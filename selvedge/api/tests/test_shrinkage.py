from __future__ import annotations

import math

import pytest

from pipeline.similarities import shrinkage_score


class TestShrinkageScore:
    """Unit tests for the Bayesian-style shrinkage helper."""

    def test_strength_zero_reproduces_original_score(self) -> None:
        assert shrinkage_score(0.8, support=3, shrinkage_strength=0) == pytest.approx(0.8)
        assert shrinkage_score(0.25, support=10, shrinkage_strength=0) == pytest.approx(0.25)

    def test_strength_positive_reduces_score(self) -> None:
        # 0.8 * 3 / (3 + 5) = 0.3
        assert shrinkage_score(0.8, support=3, shrinkage_strength=5) == pytest.approx(0.3)
        assert shrinkage_score(0.8, support=10, shrinkage_strength=5) == pytest.approx(
            0.8 * 10 / 15
        )

    def test_strength_ten(self) -> None:
        # 0.8 * 3 / (3 + 10) = 0.1846...
        assert shrinkage_score(0.8, support=3, shrinkage_strength=10) == pytest.approx(
            0.8 * 3 / 13
        )

    def test_strength_twenty(self) -> None:
        # 0.8 * 20 / (20 + 20) = 0.4
        assert shrinkage_score(0.8, support=20, shrinkage_strength=20) == pytest.approx(0.4)

    def test_zero_support_with_positive_strength_yields_zero(self) -> None:
        assert shrinkage_score(0.8, support=0, shrinkage_strength=5) == pytest.approx(0.0)
        assert shrinkage_score(0.8, support=0, shrinkage_strength=50) == pytest.approx(0.0)

    def test_zero_support_with_zero_strength_yields_original(self) -> None:
        assert shrinkage_score(0.8, support=0, shrinkage_strength=0) == pytest.approx(0.8)

    def test_negative_support_rejected(self) -> None:
        with pytest.raises(ValueError):
            shrinkage_score(0.8, support=-1, shrinkage_strength=5)

    def test_negative_shrinkage_strength_rejected(self) -> None:
        with pytest.raises(ValueError):
            shrinkage_score(0.8, support=3, shrinkage_strength=-5)

    @pytest.mark.parametrize(
        ("original", "support", "strength", "expected"),
        [
            (0.8, 3, 0, 0.8),
            (0.8, 3, 5, 0.3000),
            (0.8, 10, 5, 0.5333),
            (0.8, 20, 5, 0.6400),
            (0.8, 0, 5, 0.0000),
            (0.8, 3, 10, 0.1846),
        ],
    )
    def test_specification_table(
        self, original: float, support: float, strength: float, expected: float
    ) -> None:
        """The exact required behaviour table from the specification."""

        assert shrinkage_score(
            original, support=support, shrinkage_strength=strength
        ) == pytest.approx(expected, abs=1e-4)

    def test_no_division_by_zero(self) -> None:
        # support == 0 and strength > 0 must short-circuit to 0 without div-by-zero.
        assert shrinkage_score(0.8, support=0, shrinkage_strength=5) == 0.0
        assert not math.isinf(shrinkage_score(0.8, support=0, shrinkage_strength=5))

    def test_result_is_float(self) -> None:
        result = shrinkage_score(0.8, support=3, shrinkage_strength=5)
        assert isinstance(result, float)

    def test_does_not_apply_shrinkage_twice(self) -> None:
        # First application with strength 5, then re-apply with strength 0 -> original.
        first = shrinkage_score(0.8, support=3, shrinkage_strength=5)
        second = shrinkage_score(first, support=3, shrinkage_strength=0)
        assert second == pytest.approx(first)
