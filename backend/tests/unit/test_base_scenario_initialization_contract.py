"""Documents unresolved Base Scenario initialization — no SQL or seed writes."""
import inspect

from price_track.services.scenarios import ScenarioService


def test_create_always_persists_saved_kind_only():
    """POST /scenarios capture path never inserts scenario_kind='Base'."""
    source = inspect.getsource(ScenarioService.create)
    assert "scenario_kind='Saved'" in source or 'scenario_kind="Saved"' in source
    assert "scenario_kind='Base'" not in source


def test_no_service_method_captures_base_snapshot():
    """Base capture is invoked from Save Draft, not ScenarioService.create."""
    public = [name for name in dir(ScenarioService) if not name.startswith("_")]
    capture_names = [name for name in public if "base" in name.lower() and "create" in name.lower()]
    assert capture_names == []


def test_rollout_not_hardcoded_in_policy_module():
    from price_track.policies import base_scenario_policy as policy

    assert not hasattr(policy, 'BASE_CAPTURE_ELIGIBLE_SINCE')