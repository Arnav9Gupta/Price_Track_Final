"""Read-only historical pricing version inputs (immutable snapshot tables)."""
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from price_track.db.transactions import price_transaction
from price_track.services.resources import ResourceService


class VersionSnapshotReadService:
    def __init__(self, session, principal, scope_service=None):
        self.session = session
        self.principal = principal
        self.scope = scope_service or ResourceService(session, principal)

    def snapshot(self, case_id: UUID, version_number: int):
        with price_transaction(self.session):
            self.scope.scope(case_id)
            if version_number < 1:
                raise HTTPException(422, 'Invalid version number')
            header = self.session.execute(
                text(
                    '''
                    SELECT version_id, version_number, version_status, approved_at, captured_at,
                           captured_draft_revision, hours_per_month, bench_loading_pct,
                           currency_code, discount_pct
                    FROM pt.pricing_version
                    WHERE case_id=:case_id AND version_number=:n
                    '''
                ),
                {'case_id': str(case_id), 'n': version_number},
            ).mappings().first()
            if not header:
                raise HTTPException(404, 'Pricing version not found for this case')
            version_id = str(header['version_id'])
            resources = [
                dict(row)
                for row in self.session.execute(
                    text(
                        '''
                        SELECT version_resource_id, delivery_side, category_snapshot, role_ref,
                               experience_snapshot, location_type, people, months, billability_pct,
                               unused_capacity_covered, original_cost_rate, original_price_rate,
                               effective_cost_rate, effective_price_rate, rate_source_ref,
                               rate_currency, notes, source_draft_resource_id
                        FROM pt.version_resource
                        WHERE version_id=:v
                        ORDER BY delivery_side, version_resource_id
                        '''
                    ),
                    {'v': version_id},
                ).mappings()
            ]
            costs = [
                dict(row)
                for row in self.session.execute(
                    text(
                        '''
                        SELECT vac.cost_type_id, t.cost_code, t.cost_item_name, t.fixed_notes,
                               vac.quantity, vac.unit_cost, vac.months, vac.total_cost,
                               vac.saved_by, vac.saved_at
                        FROM pt.version_additional_cost vac
                        JOIN pt.additional_cost_type t ON t.cost_type_id = vac.cost_type_id
                        WHERE vac.version_id=:v
                        ORDER BY t.display_order, vac.cost_type_id
                        '''
                    ),
                    {'v': version_id},
                ).mappings()
            ]
            preview_row = self.session.execute(
                text(
                    '''
                    SELECT TOP (1) preview_json, blockers_json, financial_status
                    FROM pt.version_provisional_result
                    WHERE version_id=:v
                    '''
                ),
                {'v': version_id},
            ).mappings().first()
            financial_row = self.session.execute(
                text(
                    '''
                    SELECT TOP (1) onshore_cost, offshore_cost, bench_cost, additional_cost,
                           total_cost, total_revenue
                    FROM pt.version_financial_result
                    WHERE version_id=:v
                    '''
                ),
                {'v': version_id},
            ).mappings().first()
            assumptions = {
                'hours_per_month': header.get('hours_per_month'),
                'bench_loading_pct': header.get('bench_loading_pct'),
                'currency_code': header.get('currency_code'),
                'discount_pct': header.get('discount_pct'),
            }
            return {
                'version_id': version_id,
                'version_number': int(header['version_number']),
                'version_status': header['version_status'],
                'approved_at': header.get('approved_at'),
                'captured_at': header.get('captured_at'),
                'captured_draft_revision': header.get('captured_draft_revision'),
                'assumptions': assumptions,
                'resources': resources,
                'additional_costs': costs,
                'provisional_result': dict(preview_row) if preview_row else None,
                'financial_result': dict(financial_row) if financial_row else None,
            }