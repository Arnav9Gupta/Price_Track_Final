"""Pending Step 6G tests: Save Draft plus explicit unsupported-operation gates."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from price_track.services.drafts import DraftSaveService
from price_track.services.scenarios import current_revision
from price_track.services.snapshots import SnapshotPreparationService


class Session:
    def __init__(self,repo):self.repo=repo
    @contextmanager
    def begin(self):
        before=deepcopy(self.repo.state)
        try:yield
        except Exception:
            self.repo.state=before
            raise


class Repo:
    def __init__(self):
        self.case=str(uuid4());self.draft=str(uuid4())
        self.state=dict(draft=dict(case_id=self.case,draft_id=self.draft,draft_status='Editable',
            vertical=None,currency_code='USD',hours_per_month=Decimal(160),
            bench_loading_pct=Decimal('.05'),discount_pct=None,calculation_revision='existing',
            applied_scenario_id=None),resources=[],costs=[],catalog=[])
        self.contract=True
        self.fail=False
    def draft_save_contract(self):return self.contract
    def current_state(self,draft_id):
        assert str(draft_id)==self.draft
        # This matches ScenarioRepository's explicit SELECT: save metadata is excluded.
        return deepcopy({**self.state,'draft':{k:v for k,v in self.state['draft'].items()
            if k not in ('saved_at','saved_by','saved_revision')}})
    def save_draft(self,case,draft,actor,revision):
        if self.fail:raise RuntimeError('injected persistence failure')
        ts = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc).replace(tzinfo=None)
        self.state['draft'].update(saved_at=ts, saved_by=str(actor), saved_revision=revision)
        return {'saved_at': ts, 'saved_by': actor, 'saved_revision': revision}
    def base_scenario(self,case_id):
        return None


class Scope:
    def __init__(self,repo,actor):self.repo=repo;self.actor=actor
    def scope(self,case,write=False):
        if str(case)!=self.repo.case:raise HTTPException(404,'Case not found')
        if write and self.repo.state['draft']['draft_status']!='Editable':raise HTTPException(409,'Draft not editable')
        return self.repo.draft


def service(repo):
    actor=SimpleNamespace(user_id=uuid4())
    return DraftSaveService(Session(repo),actor,repo,Scope(repo,actor))


def test_6g_pending_01_save_revision_stale_and_metadata_excluded():
    repo=Repo();svc=service(repo);revision=current_revision(repo.current_state(repo.draft))
    result=svc.save(repo.case,revision)
    assert result['saved_revision']==revision
    assert current_revision(repo.current_state(repo.draft))==revision
    repo.state['draft']['hours_per_month']=Decimal(168)
    assert current_revision(repo.current_state(repo.draft))!=result['saved_revision']
    with pytest.raises(HTTPException) as error:svc.save(repo.case,revision)
    assert error.value.status_code==409
    repo.contract=False
    with pytest.raises(HTTPException) as error:svc.save(repo.case,current_revision(repo.current_state(repo.draft)))
    assert error.value.status_code==409


def test_6g_pending_02_unverified_version_persistence_is_blocked():
    repo=Repo();before=deepcopy(repo.state)
    with pytest.raises(HTTPException) as error:SnapshotPreparationService(Session(repo),object()).persist(object())
    assert error.value.status_code==422 and repo.state==before


def test_6g_pending_06_save_transaction_rolls_back_on_error():
    repo=Repo();svc=service(repo);repo.fail=True;before=deepcopy(repo.state)
    with pytest.raises(RuntimeError,match='injected persistence failure'):
        svc.save(repo.case,current_revision(repo.current_state(repo.draft)))
    assert repo.state==before
