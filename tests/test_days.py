"""resolve_days: new multi-select and the legacy workdays_only switch."""
import importlib.util
from pathlib import Path
import sys

_spec = importlib.util.spec_from_file_location(
    "mav_vonatinfo_const",
    Path(__file__).parents[1] / "custom_components" / "mav_vonatinfo" / "const.py",
)
const = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = const
_spec.loader.exec_module(const)


def test_default_all_days():
    assert const.resolve_days({}) == const.WEEKDAYS


def test_legacy_workdays_only():
    assert const.resolve_days({"workdays_only": True}) == ["mon", "tue", "wed", "thu", "fri"]
    assert const.resolve_days({"workdays_only": False}) == const.WEEKDAYS


def test_days_win_and_are_ordered():
    assert const.resolve_days({"days": ["sun", "sat"], "workdays_only": True}) == ["sat", "sun"]
