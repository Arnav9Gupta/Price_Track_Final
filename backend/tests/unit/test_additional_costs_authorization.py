"""Additional Costs PUT aligns with financial write + case write (ResourceService.scope write=True)."""


def test_save_additional_costs_route_uses_case_write_and_financial_guard():
    import inspect
    from price_track.api.v1 import additional_costs as mod

    src = inspect.getsource(mod.save_additional_costs)
    assert 'require_view_costs_for_write' in src
    assert 'scope(case_id,write=True)' in src.replace(' ', '')