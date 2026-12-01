"""pt.cola_rule master (effective-dated) and read-only pt.version_cola snapshots."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import text

from price_track.domain.cola_pct import (
    display_percent_to_storage,
    interpret_stored_cola_pct,
    storage_to_display_percent,
)

COLA_DISPLAY_OWNER = 'Finance / Admin'
# Development grid + any region_ref already present in pt.cola_rule (e.g. APAC).
ADMIN_COLA_REGION_REFS = ('APAC', 'India', 'US', 'LatAm', 'Europe', 'North America')
DEFAULT_REGION_REFS = ADMIN_COLA_REGION_REFS


class ColaRuleRepository:
    def __init__(self, session):
        self.session = session

    def schema_ok(self) -> bool:
        cols = {
            str(r).lower()
            for r in self.session.execute(
                text(
                    '''
                SELECT c.name FROM sys.columns c
                JOIN sys.tables t ON t.object_id = c.object_id
                WHERE t.schema_id = SCHEMA_ID(N'pt') AND t.name = N'cola_rule'
                '''
                ),
            ).scalars()
        }
        required = {
            'cola_rule_id',
            'region_ref',
            'rule_version',
            'cola_pct',
            'effective_from',
            'effective_to',
            'configured_by',
            'created_at',
        }
        return required <= cols

    def active_rule(self, region_ref: str, *, as_of: datetime | None = None) -> dict | None:
        ref = (region_ref or '').strip()
        if not ref:
            return None
        when = as_of or datetime.now(timezone.utc).replace(tzinfo=None)
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1)
                cola_rule_id, region_ref, rule_version, cola_pct,
                effective_from, effective_to, configured_by, created_at
            FROM pt.cola_rule
            WHERE region_ref = :region
              AND effective_from <= :as_of
              AND (effective_to IS NULL OR effective_to > :as_of)
            ORDER BY rule_version DESC, effective_from DESC
            '''
            ),
            {'region': ref, 'as_of': when},
        ).mappings().first()
        return dict(row) if row else None

    def active_rules_catalog(self, *, as_of: datetime | None = None) -> list[dict]:
        when = as_of or datetime.now(timezone.utc).replace(tzinfo=None)
        refs = self._allowed_region_refs()
        out: list[dict] = []
        for ref in sorted(refs):
            rule = self.active_rule(ref, as_of=when)
            if rule:
                out.append(self._public_row(rule))
            else:
                out.append(
                    {
                        'region': ref,
                        'cola_pct': None,
                        'set_by': COLA_DISPLAY_OWNER,
                        'cola_rule_id': None,
                        'rule_version': None,
                        'effective_from': None,
                        'effective_to': None,
                    }
                )
        return out

    def _allowed_region_refs(self) -> set[str]:
        allowed = set(ADMIN_COLA_REGION_REFS)
        allowed.update(
            str(r)
            for r in self.session.execute(text('SELECT DISTINCT region_ref FROM pt.cola_rule')).scalars()
        )
        return allowed

    def save_active_pct(
        self,
        region_ref: str,
        cola_pct: Decimal,
        actor_id: UUID,
        *,
        expected_cola_rule_id: UUID | None = None,
    ) -> dict:
        ref = region_ref.strip()
        if ref not in self._allowed_region_refs():
            raise ValueError('Unknown region')
        try:
            stored_pct = display_percent_to_storage(cola_pct)
        except ValueError as exc:
            raise ValueError('COLA % out of range') from exc

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        overlap_count = self.session.scalar(
            text(
                '''
            SELECT COUNT(*)
            FROM pt.cola_rule
            WHERE region_ref = :region
              AND effective_from <= :as_of
              AND (effective_to IS NULL OR effective_to > :as_of)
            '''
            ),
            {'region': ref, 'as_of': now},
        )
        if overlap_count and int(overlap_count) > 1:
            raise ValueError('Overlapping active COLA rules; resolve in database before editing')

        active = self.active_rule(ref, as_of=now)
        if expected_cola_rule_id and active:
            if str(active['cola_rule_id']) != str(expected_cola_rule_id):
                raise ValueError('COLA rule changed; reload and try again')

        previous_pct = str(active['cola_pct']) if active and active.get('cola_pct') is not None else None
        if active and active.get('cola_pct') == stored_pct:
            return {
                'previous_cola_pct': previous_pct,
                'new_cola_pct': str(stored_pct),
                'changed': False,
            }

        if active:
            self.session.execute(
                text(
                    '''
                UPDATE pt.cola_rule
                SET effective_to = :now
                WHERE cola_rule_id = :id AND (effective_to IS NULL OR effective_to > :now)
                '''
                ),
                {'now': now, 'id': str(active['cola_rule_id'])},
            )

        next_version = self.session.scalar(
            text(
                '''
            SELECT ISNULL(MAX(rule_version), 0) + 1
            FROM pt.cola_rule WHERE region_ref = :region
            '''
            ),
            {'region': ref},
        )
        new_id = uuid4()
        self.session.execute(
            text(
                '''
            INSERT INTO pt.cola_rule (
                cola_rule_id, region_ref, rule_version, cola_pct,
                effective_from, effective_to, configured_by, created_at
            )
            VALUES (
                :id, :region, :version, :pct, :from, NULL, :by, :created
            )
            '''
            ),
            {
                'id': str(new_id),
                'region': ref,
                'version': int(next_version or 1),
                'pct': stored_pct,
                'from': now,
                'by': str(actor_id),
                'created': now,
            },
        )
        self._audit(actor_id, ref, previous_pct, str(stored_pct), int(next_version or 1))
        return {
            'previous_cola_pct': previous_pct,
            'new_cola_pct': str(stored_pct),
            'cola_rule_id': str(new_id),
            'rule_version': int(next_version or 1),
            'changed': True,
        }

    def version_cola_snapshots_for_case(self, case_id: UUID) -> list[dict]:
        if self.session.scalar(text("SELECT OBJECT_ID(N'pt.version_cola', N'U')")) is None:
            return []
        rows = self.session.execute(
            text(
                '''
            SELECT
                vc.version_cola_id,
                vc.version_id,
                vc.cola_rule_id,
                vc.region_snapshot,
                vc.cola_pct,
                vc.rule_effective_from,
                vc.renewal_source_ref,
                pv.version_number
            FROM pt.version_cola AS vc
            INNER JOIN pt.pricing_version AS pv ON pv.version_id = vc.version_id
            WHERE pv.case_id = :cid
            ORDER BY pv.version_number DESC, vc.rule_effective_from DESC
            '''
            ),
            {'cid': str(case_id)},
        ).mappings()
        out: list[dict] = []
        for row in rows:
            item = dict(row)
            display, storage_raw, invalid, invalid_reason = interpret_stored_cola_pct(item.get('cola_pct'))
            item['cola_pct_display'] = display
            item['cola_pct_storage'] = storage_raw
            item['cola_pct_invalid'] = invalid
            item['cola_pct_invalid_reason'] = invalid_reason
            item['set_by'] = COLA_DISPLAY_OWNER
            out.append(item)
        return out

    def version_cola_for_version(self, version_id: UUID) -> dict | None:
        if self.session.scalar(text("SELECT OBJECT_ID(N'pt.version_cola', N'U')")) is None:
            return None
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1)
                version_cola_id, version_id, cola_rule_id,
                region_snapshot, cola_pct, rule_effective_from, renewal_source_ref
            FROM pt.version_cola
            WHERE version_id = :vid
            ORDER BY rule_effective_from DESC
            '''
            ),
            {'vid': str(version_id)},
        ).mappings().first()
        return dict(row) if row else None

    @staticmethod
    def _public_row(rule: dict) -> dict:
        pct = rule.get('cola_pct')
        display, storage_raw, invalid, invalid_reason = interpret_stored_cola_pct(pct)
        return {
            'region': rule.get('region_ref'),
            'cola_pct': display,
            'cola_pct_storage': storage_raw,
            'cola_pct_invalid': invalid,
            'cola_pct_invalid_reason': invalid_reason,
            'set_by': COLA_DISPLAY_OWNER,
            'cola_rule_id': str(rule['cola_rule_id']),
            'rule_version': int(rule['rule_version']) if rule.get('rule_version') is not None else None,
            'effective_from': rule['effective_from'].isoformat() if rule.get('effective_from') else None,
            'effective_to': rule['effective_to'].isoformat() if rule.get('effective_to') else None,
        }

    def _audit(self, actor_id: UUID, region: str, previous: str | None, new: str, version: int) -> None:
        details = json.dumps(
            {
                'region_ref': region,
                'previous_cola_pct': previous,
                'new_cola_pct': new,
                'rule_version': version,
            }
        )
        if self.session.scalar(text("SELECT OBJECT_ID(N'pt.case_event', N'U')")) is None:
            return
        self.session.execute(
            text(
                '''
            INSERT INTO pt.case_event (
                event_id, case_id, actor_user_id, event_type, details_json, occurred_at
            )
            SELECT TOP (1) :eid, pc.case_id, :actor, N'AdminColaMasterChanged', :details, SYSUTCDATETIME()
            FROM pt.pricing_case AS pc
            ORDER BY pc.created_at
            '''
            ),
            {'eid': str(uuid4()), 'actor': str(actor_id), 'details': details},
        )

    @staticmethod
    def map_case_region_to_ref(case_region: str | None) -> str | None:
        if not case_region:
            return None
        s = case_region.strip()
        if not s:
            return None
        low = s.lower()
        aliases = {
            'india': 'India',
            'in': 'India',
            'us': 'US',
            'usa': 'US',
            'united states': 'US',
            'delaware': 'US',
            'latam': 'LatAm',
            'latin america': 'LatAm',
            'brazil': 'LatAm',
            'são paulo': 'LatAm',
            'sao paulo': 'LatAm',
            'apac': 'APAC',
            'asia pacific': 'APAC',
            'asia-pacific': 'APAC',
            'europe': 'Europe',
            'emea': 'Europe',
            'north america': 'North America',
            'namer': 'North America',
            'americas': 'North America',
        }
        if low in aliases:
            return aliases[low]
        for ref in ADMIN_COLA_REGION_REFS:
            if ref.lower() == low:
                return ref
        return s

    def resolve_region_ref(self, opportunity_region: str | None) -> str | None:
        """Map Salesforce opportunity region text to pt.cola_rule.region_ref (case-insensitive)."""
        mapped = self.map_case_region_to_ref(opportunity_region)
        if not mapped:
            return None
        canonical = self.session.execute(
            text(
                '''
            SELECT TOP (1) region_ref
            FROM pt.cola_rule
            WHERE LOWER(LTRIM(RTRIM(region_ref))) = LOWER(LTRIM(RTRIM(:ref)))
            ORDER BY rule_version DESC
            '''
            ),
            {'ref': mapped},
        ).scalar_one_or_none()
        if canonical:
            return str(canonical)
        return mapped