import logging
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from price_track.db.transactions import price_transaction
from price_track.diagnostics.approval_sql import (
    log_resource_persistence_failure,
    resource_sql_phase_marker,
)
from price_track.policies.resource_rate_currency import backfill_usd_rate_currency_for_working_draft
from price_track.repositories.resources import ResourceRepository, COLUMNS
from price_track.services.case_access import CaseAccessContext, CaseAccessService

_RATE_PROVENANCE_KEYS = frozenset({'rate_source_ref'})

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
_CLASSIFICATION_PATCH_KEYS = frozenset(
    {'delivery_side', 'category_snapshot', 'role_ref', 'experience_snapshot'},
)
_PRICING_MASTER_REF = 'Pricing Master'
_log = logging.getLogger('price_track.resources')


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


def _merge_master_rate_provenance(session, stored: dict, changes: dict) -> dict:
    """Resolve rate_source_ref from authorized Pricing Master lookup; never trust the client."""
    from price_track.calculations.master_cost_lookup import master_cost_per_hour, master_price_per_hour

    merged = dict(changes)
    merged.pop('rate_source_ref', None)

    rates_touched = bool(set(changes) & _RATE_PATCH_KEYS)
    class_touched = bool(set(changes) & _CLASSIFICATION_PATCH_KEYS)
    if not rates_touched and not class_touched:
        return merged

    side = merged.get('delivery_side', stored.get('delivery_side'))
    cat = merged.get('category_snapshot', stored.get('category_snapshot'))
    role = merged.get('role_ref', stored.get('role_ref'))
    exp = merged.get('experience_snapshot', stored.get('experience_snapshot'))
    cost_in = merged.get('effective_cost_rate', stored.get('effective_cost_rate'))
    price_in = merged.get('effective_price_rate', stored.get('effective_price_rate'))

    def _manual_or_unmatched_provenance() -> dict:
        merged['rate_source_ref'] = None
        return merged

    if cost_in is None or price_in is None:
        return _manual_or_unmatched_provenance()

    if session is None or not hasattr(session, 'scalar'):
        return _manual_or_unmatched_provenance()

    with resource_sql_phase_marker('resource_pricing_master_lookup'):
        master_cost = master_cost_per_hour(
            session,
            delivery_side=side,
            category_snapshot=cat,
            role_ref=role,
            experience_snapshot=exp,
        )
        master_price = master_price_per_hour(
            session,
            delivery_side=side,
            category_snapshot=cat,
            role_ref=role,
            experience_snapshot=exp,
        )
    if master_cost is None or master_price is None:
        return _manual_or_unmatched_provenance()

    rates_match_master = _decimal_equal(cost_in, master_cost) and _decimal_equal(price_in, master_price)
    if rates_match_master:
        merged['rate_source_ref'] = _PRICING_MASTER_REF
        if rates_touched and not (merged.get('location_type') or stored.get('location_type')):
            merged['location_type'] = (str(side or '').strip() or None) or stored.get('location_type')
        return merged

    return _manual_or_unmatched_provenance()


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

    def mutate(
        self,
        case_id,
        operation,
        resource_id=None,
        payload=None,
        *,
        request_id=None,
    ):
        op_name = f'resource_{operation}'
        result = None
        transaction_committed = False
        persistence_phase = 'resource_begin'
        try:
            with price_transaction(self.session):
                persistence_phase = 'resource_working_draft_resolve'
                draft_row = self.repo.draft(case_id, True)
                if not draft_row:
                    raise HTTPException(404, 'Working Draft not found')
                ctx = CaseAccessContext(
                    case_id=UUID(str(case_id)),
                    created_by=UUID(str(draft_row['created_by'])),
                    draft_id=UUID(str(draft_row['draft_id'])),
                    draft_status=draft_row['draft_status'],
                )
                draft = draft_row['draft_id']
                draft_currency = draft_row.get('currency_code')
                if operation == 'create':
                    persistence_phase = 'resource_authorization'
                    self._authorize_resource_write(ctx, operation, None, None)
                    row = {c: None for c in COLUMNS}
                    row.update(payload.model_dump(), draft_resource_id=str(uuid4()), draft_id=str(draft))
                    backfill_usd_rate_currency_for_working_draft(
                        row,
                        draft_currency_code=draft_currency,
                    )
                    client_rate_ref = row.get('rate_source_ref')
                    row['rate_source_ref'] = None
                    rate_changes = {
                        k: row.get(k) for k in _RATE_PATCH_KEYS if row.get(k) is not None
                    }
                    if client_rate_ref is not None:
                        rate_changes['rate_source_ref'] = client_rate_ref
                    persistence_phase = 'resource_master_rate_provenance'
                    row.update(_merge_master_rate_provenance(self.session, row, rate_changes))
                    if 'rate_source_ref' not in row:
                        row['rate_source_ref'] = None
                    persistence_phase = 'resource_insert'
                    self.repo.insert(row)
                    result = row
                else:
                    if operation == 'update':
                        persistence_phase = 'resource_existing_load'
                        old = dict(self.require_resource(draft, resource_id))
                        changes = payload.model_dump(exclude_unset=True)
                        backfill_usd_rate_currency_for_working_draft(
                            changes,
                            draft_currency_code=draft_currency,
                            stored=old,
                        )
                        persistence_phase = 'resource_master_rate_provenance'
                        changes = _merge_master_rate_provenance(self.session, old, changes)
                        persistence_phase = 'resource_authorization'
                        self._authorize_resource_write(ctx, operation, old, changes)
                        persistence_phase = 'resource_update'
                        self.repo.update(draft, resource_id, changes)
                        result = old | changes
                    else:
                        persistence_phase = 'resource_authorization'
                        self._authorize_resource_write(ctx, operation, None, None)
                        persistence_phase = 'resource_delete'
                        self.repo.delete(draft, resource_id)
                        result = None
                persistence_phase = 'resource_working_draft_touch'
                self.repo.touch(draft)
                persistence_phase = 'resource_transaction_commit'
            transaction_committed = True
            if result is None:
                return result
            from price_track.security.financial_guard import FinancialGuard

            persistence_phase = 'resource_financial_guard'
            return FinancialGuard(self.session, self.principal).apply_resource_rows([result])[0]
        except HTTPException:
            raise
        except ValueError:
            _log.error(
                'resource_insert_bind_invalid operation=%s case_id=%s resource_id=%s request_id=%s phase=%s',
                op_name,
                case_id,
                resource_id,
                request_id,
                persistence_phase,
            )
            raise HTTPException(422, 'Resource insert payload is incomplete') from None
        except IntegrityError as exc:
            log_resource_persistence_failure(
                _log,
                operation=op_name,
                case_id=case_id,
                resource_id=resource_id,
                session=self.session,
                exc=exc,
                request_id=request_id,
                persistence_phase=persistence_phase,
                transaction_committed=transaction_committed,
            )
            _log.warning(
                'Failed resource operation (integrity). operation=%s case_id=%s resource_id=%s request_id=%s phase=%s',
                op_name,
                case_id,
                resource_id,
                request_id,
                persistence_phase,
            )
            raise HTTPException(409, 'Resource operation conflicts with related records') from None
        except SQLAlchemyError as exc:
            log_resource_persistence_failure(
                _log,
                operation=op_name,
                case_id=case_id,
                resource_id=resource_id,
                session=self.session,
                exc=exc,
                request_id=request_id,
                persistence_phase=persistence_phase,
                transaction_committed=transaction_committed,
            )
            _log.error(
                'Failed resource operation. operation=%s case_id=%s resource_id=%s request_id=%s phase=%s',
                op_name,
                case_id,
                resource_id,
                request_id,
                persistence_phase,
            )
            raise HTTPException(503, 'Resource database operation unavailable') from None
