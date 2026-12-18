"""Documents unresolved Base Scenario initialization — no SQL or seed writes."""
import inspect

from price_track.services.scenarios import ScenarioService


def test_create_always_persists_saved_kind_only():
    """POST /scenarios capture path never inserts scenario_kind='Base'."""
    create_src = inspect.getsource(ScenarioService.create)
    insert_src = inspect.getsource(ScenarioService._insert_scenario)
    assert "scenario_kind='Saved'" in insert_src or 'scenario_kind="Saved"' in insert_src
    assert "scenario_kind='Base'" not in create_src
    assert "scenario_kind='Base'" not in insert_src


def test_no_service_method_captures_base_snapshot():
    """Base capture is invoked from Save Draft, not ScenarioService.create."""
    public = [name for name in dir(ScenarioService) if not name.startswith("_")]
    capture_names = [name for name in public if "base" in name.lower() and "create" in name.lower()]
    assert capture_names == []


def test_rollout_not_hardcoded_in_policy_module():
    from price_track.policies import base_scenario_policy as policy

    assert not hasattr(policy, 'BASE_CAPTURE_ELIGIBLE_SINCE')