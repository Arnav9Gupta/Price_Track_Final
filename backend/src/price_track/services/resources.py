from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from price_track.db.transactions import price_transaction
from price_track.policies.resource_rate_currency import backfill_usd_rate_currency_for_working_draft
from price_track.repositories.resources import ResourceRepository, COLUMNS
from price_track.services.case_access import CaseAccessContext, CaseAccessService

_STRUCTURAL_PATCH_KEYS = frozenset(
    {
        'delivery_side',
        'category_snapshot',
        'role_ref',
        'experience_snapshot',
        'location_type',
        'people',
        'months',
        'billability_pct',
        'unused_capacity_covered',
        'notes',
        'rate_currency',
    }
)
_RATE_PATCH_KEYS = frozenset({'effective_cost_rate', 'effective_price_rate'})


def _decimal_equal(left, right) -> bool:
    if left is None and right is None:
        return True
    if left is None or right is None:
        return False
    return Decimal(str(left)).normalize() == Decimal(str(right)).normalize()


def _patch_field_equal(key: str, stored, incoming) -> bool:
    if key == 'unused_capacity_covered':
        return bool(stored) == bool(incoming)
    if key == 'delivery_side':
        return _canonical_delivery_side(stored) == _canonical_delivery_side(incoming)
    if key in {'people', 'months', 'billability_pct', 'effective_cost_rate', 'effective_price_rate'}:
        return _decimal_equal(stored, incoming)
    return str(stored or '').strip() == str(incoming or '').strip()


def _effective_rate_only_patch(stored: dict, changes: dict) -> bool:
    """True when PATCH only changes effective hourly rates (structural fields unchanged vs stored row)."""
    if not changes:
        return False
    if not (set(changes) & _RATE_PATCH_KEYS):
        return False
    for key in _STRUCTURAL_PATCH_KEYS:
        if key not in changes:
            continue
        if key == 'rate_currency':
            stored_ccy = stored.get('rate_currency')
            incoming = changes.get('rate_currency')
            if stored_ccy is None and str(incoming or '').strip().upper() == 'USD':
                continue
        if not _patch_field_equal(key, stored.get(key), changes[key]):
            return False
    return True


def _canonical_delivery_side(value) -> str:
    text = str(value or '').strip().lower()
    if text == 'onshore':
        return 'Onshore'
    if text == 'offshore':
        return 'Offshore'
    return str(value or '').strip()


class ResourceService:
    def __init__(self,session,principal,repository=None,case_access=None):
        self.session=session; self.principal=principal
        self.repo=repository if repository is not None else ResourceRepository(session)
        self.case_access=case_access or CaseAccessService(session,principal)
    def scope(self,case_id,write=False):
        draft=self.repo.draft(case_id,write)
        if not draft:raise HTTPException(404,'Working Draft not found')
        self.case_access.authorize(
            CaseAccessContext(
                case_id=UUID(str(case_id)),
                created_by=UUID(str(draft['created_by'])),
                draft_id=UUID(str(draft['draft_id'])),
                draft_status=draft['draft_status'],
            ),
            write=write,
        )
        return draft['draft_id']
    def list(self, case_id, side=None):
        from price_track.security.financial_guard import FinancialGuard

        rows = self.repo.list(self.scope(case_id), side)
        out = [{**dict(row), 'delivery_side': _canonical_delivery_side(row['delivery_side'])} for row in rows]
        return FinancialGuard(self.session, self.principal).apply_resource_rows(out)

    def get(self, case_id, resource_id):
        from price_track.security.financial_guard import FinancialGuard

        row = dict(self.require_resource(self.scope(case_id), resource_id))
        guarded = FinancialGuard(self.session, self.principal).apply_resource_rows([row])
        return guarded[0]
    def require_resource(self,draft,resource):
        row=self.repo.get(draft,resource)
        if row is None:raise HTTPException(404,'Resource not found in Working Draft')
        return row
    def _authorize_resource_write(self, ctx: CaseAccessContext, operation: str, stored: dict | None, changes: dict | None) -> None:
        if operation in {'create', 'delete'}:
            self.case_access.authorize(ctx, write=True)
            return
        if self.case_access.can_write_resources(ctx):
            self.case_access.authorize(ctx, write=True)
            return
        if (
            operation == 'update'
            and stored is not None
            and changes is not None
            and _effective_rate_only_patch(stored, changes)
            and self.case_access.can_write_effective_rates(ctx)
        ):
            self.case_access.authorize(ctx, write=False)
            return
        self.case_access.authorize(ctx, write=True)

    def mutate(self,case_id,operation,resource_id=None,payload=None):
        try:
            with price_transaction(self.session):
                draft_row=self.repo.draft(case_id,True)
                if not draft_row:
                    raise HTTPException(404,'Working Draft not found')
                ctx=CaseAccessContext(
                    case_id=UUID(str(case_id)),
                    created_by=UUID(str(draft_row['created_by'])),
                    draft_id=UUID(str(draft_row['draft_id'])),
                    draft_status=draft_row['draft_status'],
                )
                draft=draft_row['draft_id']
                draft_currency = draft_row.get('currency_code')
                if operation=='create':
                    self._authorize_resource_write(ctx, operation, None, None)
                    row={c:None for c in COLUMNS}
                    row.update(payload.model_dump(),draft_resource_id=str(uuid4()),draft_id=str(draft))
                    backfill_usd_rate_currency_for_working_draft(
                        row,
                        draft_currency_code=draft_currency,
                    )
                    self.repo.insert(row);result=row
                else:
                    old=dict(self.require_resource(draft,resource_id))
                    if operation=='update':
                        changes=payload.model_dump(exclude_unset=True)
                        backfill_usd_rate_currency_for_working_draft(
                            changes,
                            draft_currency_code=draft_currency,
                            stored=old,
                        )
                        self._authorize_resource_write(ctx, operation, old, changes)
                        self.repo.update(draft,resource_id,changes);result=old|changes
                    else:
                        self._authorize_resource_write(ctx, operation, None, None)
                        self.repo.delete(draft,resource_id);result=None
                self.repo.touch(draft)
            if result is None:
                return result
            from price_track.security.financial_guard import FinancialGuard
            return FinancialGuard(self.session, self.principal).apply_resource_rows([result])[0]
        except IntegrityError:
            raise HTTPException(409,'Resource operation conflicts with related records') from None
        except SQLAlchemyError:
            raise HTTPException(503,'Resource database operation unavailable') from None
