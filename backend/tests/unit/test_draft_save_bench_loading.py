from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from price_track.services.drafts import DraftSaveService
from price_track.services.scenarios import current_revision


class Session:
    def __init__(self, repo):
        self.repo = repo

    @contextmanager
    def begin(self):
        before = deepcopy(self.repo.state)
        try:
            yield
        except Exception:
            self.repo.state = before
            raise


class Repo:
    def __init__(self):
        self.case = str(uuid4())
        self.draft = str(uuid4())
        self.state = dict(
            draft=dict(
                case_id=self.case,
                draft_id=self.draft,
                draft_status='Editable',
                vertical=None,
                currency_code='USD',
                hours_per_month=Decimal(160),
                bench_loading_pct=Decimal('0.05'),
                discount_pct=None,
                calculation_revision='existing',
                applied_scenario_id=None,
            ),
            resources=[],
            costs=[],
            catalog=[],
        )
        self.applied = []

    def draft_save_contract(self):
        return True

    def current_state(self, draft_id):
        assert str(draft_id) == self.draft
        return deepcopy(
            {
                **self.state,
                'draft': {
                    k: v
                    for k, v in self.state['draft'].items()
                    if k not in ('saved_at', 'saved_by', 'saved_revision')
                },
            }
        )

    def apply_draft_assumptions(self, draft_id, assumptions):
        assert str(draft_id) == self.draft
        self.applied.append(assumptions)
        self.state['draft']['bench_loading_pct'] = assumptions['bench_loading_pct']

    def save_draft(self, case, draft, actor, revision):
        ts = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc).replace(tzinfo=None)
        self.state['draft'].update(saved_at=ts, saved_by=str(actor), saved_revision=revision)
        return {'saved_at': ts, 'saved_by': actor, 'saved_revision': revision}

    def base_scenario(self, case_id):
        return None


class Scope:
    def __init__(self, repo, actor):
        self.repo = repo
        self.actor = actor

    def scope(self, case, write=False):
        return self.repo.draft


def test_save_draft_persists_staged_bench_fraction():
    repo = Repo()
    actor = SimpleNamespace(user_id=uuid4())
    svc = DraftSaveService(Session(repo), actor, repo, Scope(repo, actor))
    revision = current_revision(repo.current_state(repo.draft))
    svc.save(repo.case, revision, bench_loading_pct=Decimal('0.10'))
    assert repo.applied
    assert repo.applied[0]['bench_loading_pct'] == Decimal('0.10')
    assert repo.state['draft']['bench_loading_pct'] == Decimal('0.10')
    saved_revision = repo.state['draft']['saved_revision']
    assert saved_revision == current_revision(repo.current_state(repo.draft))
    assert saved_revision != revision


def test_save_draft_bench_fraction_point_five():
    repo = Repo()
    actor = SimpleNamespace(user_id=uuid4())
    svc = DraftSaveService(Session(repo), actor, repo, Scope(repo, actor))
    revision = current_revision(repo.current_state(repo.draft))
    svc.save(repo.case, revision, bench_loading_pct=Decimal('0.005'))
    assert repo.state['draft']['bench_loading_pct'] == Decimal('0.005')
