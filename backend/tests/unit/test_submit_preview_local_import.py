"""Diagnostic module imports (no live SQL)."""


def test_submit_preview_local_importable():
    from price_track.diagnostics.submit_preview_local import StageResult, run_submit_preview_diagnostics

    assert StageResult('x', True, 'ok').ok is True
    assert callable(run_submit_preview_diagnostics)


def test_diagnose_script_imports_main():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / 'scripts' / 'diagnose_submit_preview.py'
    spec = importlib.util.spec_from_file_location('diagnose_submit_preview', path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert callable(module.main)