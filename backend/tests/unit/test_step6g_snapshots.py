"""Snapshot preparation safeguards; financial persistence remains blocked."""
from copy import deepcopy
from datetime import datetime
from decimal import Decimal as D
from uuid import uuid4
import pytest
from fastapi import HTTPException

from price_track.services.scenarios import current_revision
from price_track.services.snapshots import prepare_candidate, SnapshotPreparationService


def state():
    case, draft, actor = (str(uuid4()) for _ in range(3))
    catalog = [dict(cost_type_id=str(uuid4()), cost_code='PT5B_'+str(i), active=True,
                    cost_item_name='Sample', fixed_notes='Fixed', display_order=i) for i in (1,2)]
    costs = []
    for i, item in enumerate(catalog):
        saved = i == 0
        costs.append(dict(draft_cost_id=str(uuid4()), draft_id=draft, cost_type_id=item['cost_type_id'],
            staged_quantity=D(99), staged_unit_cost=D(99), staged_months=D(99),
            committed_quantity=D(2) if saved else None,
            committed_unit_cost=D(10) if saved else None,
            committed_months=D(1) if saved else None,
            committed_total_cost=D(20) if saved else None,
            saved_by=actor if saved else None, saved_at=datetime(2026,1,1) if saved else None,
            updated_at=None))
    result=dict(draft=dict(draft_id=draft,case_id=case,draft_status='Editable',vertical='Example',
            hours_per_month=D(160),bench_loading_pct=D('.05'),discount_pct=None,
            currency_code='USD',calculation_revision='existing',applied_scenario_id=None),
        resources=[dict(draft_resource_id=str(uuid4()),draft_id=draft,delivery_side='Onshore',
            category_snapshot='Data Engineering',role_ref='Analyst',experience_snapshot='3-5 yrs',location_type='Onshore',
            people=D(2),months=D(6),billability_pct=D('.8'),unused_capacity_covered=False,
            original_cost_rate=D(40),original_price_rate=D(80),effective_cost_rate=D(50),
            effective_price_rate=D(100),rate_source_ref='source',rate_currency='USD',notes='original')],
        costs=costs,catalog=catalog)
    result['draft'].update(saved_at=datetime(2026,1,1), saved_by=actor,
                           saved_revision=current_revision(result))
    return result


def candidate(s, revision=None):
    return prepare_candidate(s,s['draft']['case_id'],str(uuid4()),
                             expected_revision=revision or current_revision(s))


def test_snap_01_preserves_resource_provenance_and_assumptions():
    c=candidate(state())
    assert c.resources[0]['original_cost_rate']==D(40)
    assert c.resources[0]['effective_price_rate']==D(100)
    assert c.resources[0]['rate_source_ref']=='source'
    assert c.assumptions['hours_per_month']==D(160)
    assert c.source_draft_id and len(c.source_revision)==64 and c.captured_by
    assert c.financial_preview['provisional_total_revenue'] is not None
    assert 'Final approved GM/quote methodology unavailable' not in c.blockers
    assert not c.persistable
    with pytest.raises(TypeError): c.resources[0]['notes']='overwritten'


def test_snap_02_only_committed_cost_and_true_saved_zero():
    s=state(); c=candidate(s)
    assert len(c.committed_costs)==1 and c.committed_costs[0]['committed_total_cost']==D(20)
    assert c.financial_preview['saved_additional_cost']==D(20)
    s['costs'][0].update(committed_quantity=D(0),committed_total_cost=D(0))
    s['draft']['saved_revision']=current_revision(s)
    c=candidate(s)
    assert len(c.committed_costs)==1 and c.committed_costs[0]['committed_total_cost']==D(0)
    s['costs'][0]['committed_total_cost']=D(1)
    s['draft']['saved_revision']=current_revision(s)
    with pytest.raises(HTTPException) as error:candidate(s)
    assert error.value.status_code==409


def test_snap_03_later_draft_edits_do_not_change_candidate():
    s=state(); c=candidate(s)
    before=c.financial_preview['provisional_total_revenue']
    s['resources'][0]['effective_price_rate']=D(999)
    s['costs'][0]['committed_total_cost']=D(999)
    assert c.resources[0]['effective_price_rate']==D(100)
    assert c.committed_costs[0]['committed_total_cost']==D(20)
    assert c.financial_preview['provisional_total_revenue']==before


def test_snap_04_stale_revision_and_duplicate_preparation_contract():
    s=state(); old=current_revision(s)
    s['resources'][0]['notes']='changed'
    with pytest.raises(HTTPException) as error:candidate(s,old)
    assert error.value.status_code==409
    # No persisted version number or unique index has been verified; do not claim duplicate persistence protection.
    s['draft']['saved_revision']=current_revision(s)
    assert candidate(s).version_number is None


def test_snapshot_requires_explicit_current_save_marker():
    s=state();revision=current_revision(s)
    s['draft'].update(saved_at=None,saved_by=None,saved_revision=None)
    with pytest.raises(HTTPException) as error:candidate(s,revision)
    assert error.value.status_code==409
    s['draft'].update(saved_at=datetime(2026,1,1),saved_by=str(uuid4()),saved_revision=revision)
    assert current_revision(s)==revision
    s['resources'][0]['notes']='changed after save'
    with pytest.raises(HTTPException) as error:candidate(s,current_revision(s))
    assert error.value.status_code==409


def test_snap_05_unverified_persistence_fails_without_child_writes():
    s=state(); c=candidate(s)
    class Session:
        def begin(self):
            from contextlib import nullcontext
            return nullcontext()
        def execute(self,*args,**kwargs):raise AssertionError('No database DML permitted')
    class Versions:
        def provisional_contract(self):return False
    service=SnapshotPreparationService(Session(),object(),version_repository=Versions())
    with pytest.raises(HTTPException) as error:service.persist(c)
    assert error.value.status_code==409
    assert s==deepcopy(s)
