"""Regression: full FastAPI app import and factory (no live SQL Server)."""


def test_administration_schema_models_resolve():
    from price_track.schemas.administration import AssignmentsPayload, CaseAssignmentRow

    payload = AssignmentsPayload(cases=[])
    assert payload.cases == []
    row = CaseAssignmentRow(case_id='00000000-0000-0000-0000-000000000001')
    AssignmentsPayload(cases=[row])


def test_administration_router_imports():
    from price_track.api.v1 import administration as administration_module
    from price_track.api.v1 import version_cola as version_cola_module

    assert administration_module.router is not None
    assert version_cola_module.router is not None


def _mock_databases():
    from types import SimpleNamespace

    class _Sessions:
        def __enter__(self):
            return SimpleNamespace()

        def __exit__(self, *args):
            return False

    return SimpleNamespace(
        price_sessions=lambda: _Sessions(),
        project_sessions=lambda: _Sessions(),
        price_engine=SimpleNamespace(),
        project_engine=SimpleNamespace(),
        dispose=lambda: None,
    )


def test_app_factory_builds_application(settings):
    from price_track.main import create_app

    app = create_app(settings=settings, databases=_mock_databases())
    assert app.title == 'Price Track API'
    paths = app.openapi().get('paths') or {}
    assert '/administration/access' in paths
    assert '/pricing-cases/{case_id}/versions/cola-snapshots' in paths


def test_app_factory_entrypoint(settings, monkeypatch):
    monkeypatch.setattr('price_track.main.get_settings', lambda: settings)
    monkeypatch.setattr('price_track.main.create_connections', lambda _cfg: _mock_databases())
    from price_track.main import app_factory

    app = app_factory()
    assert app.title == 'Price Track API'


def test_create_app_with_injected_databases(settings):
    from price_track.main import create_app

    app = create_app(settings=settings, databases=_mock_databases())
    assert app.state.settings is not None