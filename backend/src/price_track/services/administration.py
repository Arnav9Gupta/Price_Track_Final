"""Administration workspace assembly (read-only by default)."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import HTTPException  # noqa: TCH002 — used by regional_cola_master

from price_track.config import get_settings
from price_track.repositories.access_control import AccessControlRepository
from price_track.policies.governance_band import inclusive_bit, normalize_governance_band
from price_track.repositories.administration import AdministrationRepository
from price_track.repositories.financial_access import FinancialAccessRepository
from price_track.security.case_permissions import (
    PRICING_ADMIN_READ,
    PRICING_ADMIN_WRITE,
    PRICING_CASE_READ,
    PRICING_CASE_WRITE,
    PRICING_FINANCIAL_VIEW,
    TECH_COE_ASSIGNMENT_ROLE,
)

ADMIN_AREAS = (
    'Users & Access',
    'Assignments',
    'Pricing Master',
    'Vertical GM Master',
    'Approval Policy',
    'Data Import',
    'System Status',
    'Audit',
)

SCOPE_BY_ROLE = {
    'tech_coe': 'Assigned cases; editable draft',
    'client_partner': 'Owned opportunities; read-only',
    'bu_head': 'Assigned BU review tasks',
    'reviewer': 'Assigned BU review tasks',
    'evp': 'Assigned BU review tasks',
    'ceo': 'Assigned BU review tasks',
    'sales': 'Assigned BU review tasks',
    'sales_lead': 'Assigned BU review tasks',
    'admin': 'All cases; read-only',
    'hr': 'Assigned HR requests',
}

ROLE_LABELS = {
    'tech_coe': 'Tech COE',
    'client_partner': 'Client Partner',
    'bu_head': 'BU Head',
    'reviewer': 'Reviewer',
    'evp': 'EVP',
    'ceo': 'CEO',
    'sales': 'Sales Lead',
    'sales_lead': 'Sales Lead',
    'admin': 'Admin',
    'hr': 'HR SPOC',
}

REFERENCE_APPROVAL_BANDS = [
    {
        'opportunity_value': 'Below $250,000',
        'gm_condition': 'Any GM',
        'sequence': 'Sales Lead',
        'source': 'reference',
    },
    {
        'opportunity_value': '$250,000–$1,000,000',
        'gm_condition': 'GM > 50%',
        'sequence': 'BU Head → Sales Lead',
        'source': 'reference',
    },
    {
        'opportunity_value': '$250,000–$1,000,000',
        'gm_condition': 'GM ≤ 50%',
        'sequence': 'BU Head → Sales Lead → EVP',
        'source': 'reference',
    },
    {
        'opportunity_value': 'Above $1,000,000',
        'gm_condition': 'Any GM',
        'sequence': 'BU Head → Sales Lead → EVP',
        'source': 'reference',
    },
]

REFERENCE_DELIVERY_MARGINS = [
    {'location': 'Onshore', 'cm_target_pct': 50, 'expected_gm_pct': 35, 'source': 'reference'},
    {'location': 'Offshore', 'cm_target_pct': 50, 'expected_gm_pct': 40, 'source': 'reference'},
]

LIVE_ROSTER = {
    'categories': ['Analytics', 'Data Engineering', 'BI', 'AIML'],
    'roles': ['Analyst', 'Senior Analyst', 'Lead Analyst'],
    'experience': ['0-2 yrs', '3-5 yrs', '6-9 yrs', '10+ yrs'],
}


class AdministrationService:
    def __init__(self, session, principal, *, access_control=None, repo=None):
        self.session = session
        self.principal = principal
        self.access_control = access_control or AccessControlRepository(session)
        self.repo = repo or AdministrationRepository(session)
        self.settings = get_settings()

    def authorize(self) -> None:
        if self.access_control.user_has_permission(self.principal.user_id, PRICING_ADMIN_READ):
            return
        if self.repo.active_admin_role(self.principal.user_id):
            return
        raise HTTPException(403, 'Administration access is not granted for this identity')

    def authorize_pricing_master_read(self) -> None:
        """Read-only pricing master for workspace/Simulation dropdowns without admin write access."""
        try:
            self.authorize()
            return
        except HTTPException:
            pass
        uid = self.principal.user_id
        for perm in (PRICING_CASE_WRITE, PRICING_CASE_READ):
            if self.access_control.user_has_permission(uid, perm):
                return
        roles = {str(r).lower().replace(' ', '_') for r in self.repo.user_roles(uid)}
        if roles & {'tech_coe', 'estimator', 'sales', 'client_partner', 'bu_head'}:
            return
        if TECH_COE_ASSIGNMENT_ROLE.replace(' ', '_').lower() in roles:
            return
        raise HTTPException(403, 'Administration access is not granted for this identity')

    def meta(self) -> dict:
        self.authorize()
        return {
            'areas': list(ADMIN_AREAS),
            'can_edit': True,
            'read_only': False,
        }

    def users_access(self) -> dict:
        self.authorize()
        fin = FinancialAccessRepository(self.session)
        financial_key = fin.canonical_permission_key()
        users_out: list[dict] = []
        for row in self.repo.dev_persona_users():
            uid = row['id']
            roles = self.repo.user_roles(uid)
            primary = next((r for r in roles if r != 'financial_view'), roles[0] if roles else 'unassigned')
            role_key = primary.lower().replace(' ', '_')
            email = str(row.get('email') or '')
            is_hr = role_key == 'hr' or email.lower().startswith('hr.')
            granted = fin.user_can_view_costs(uid, email=email)
            if is_hr and not granted:
                fin_state = 'never_hr'
            else:
                fin_state = 'granted' if granted else 'not_granted'
            users_out.append(
                {
                    'user_id': str(uid),
                    'name': row.get('display_name') or email,
                    'email': email,
                    'role': ROLE_LABELS.get(role_key, primary.replace('_', ' ').title()),
                    'role_keys': roles,
                    'scope': SCOPE_BY_ROLE.get(role_key, 'Signed-in development identity'),
                    'financial_permission': fin_state,
                }
            )
        return {
            'financial_permission_keys': [financial_key],
            'financial_keys_unverified': financial_key != PRICING_FINANCIAL_VIEW
            and not self.repo.user_has_any_permission(self.principal.user_id, [financial_key]),
            'users': users_out,
            'can_edit': True,
        }

    def assignments(self) -> dict:
        self.authorize()
        from price_track.repositories.administration_writes import AdministrationWriteRepository

        writer = AdministrationWriteRepository(self.session)
        rows = []
        for row in self.repo.case_assignments_board():
            item = dict(row)
            item['case_id'] = str(item.get('case_id')) if item.get('case_id') else None
            rows.append(item)
        tech = [{'user_id': str(r['id']), 'name': r.get('display_name') or r.get('email')} for r in writer.eligible_assignees('tech_coe')]
        bu = [{'user_id': str(r['id']), 'name': r.get('display_name') or r.get('email')} for r in writer.eligible_assignees('bu_head')]
        return {
            'cases': rows,
            'tech_coe_candidates': tech,
            'bu_head_candidates': bu,
            'read_only': False,
            'can_edit': True,
        }

    def pricing_master(self, *, delivery_side: str = 'Onshore') -> dict:
        from price_track.repositories.cola_rules import ColaRuleRepository
        from price_track.security.financial_guard import FinancialGuard

        self.authorize_pricing_master_read()
        guard = FinancialGuard(self.session, self.principal)
        side = delivery_side if delivery_side in ('Onshore', 'Offshore') else 'Onshore'
        table, rate_rows = self.repo.discover_master_rate_rows()
        cola_table, cola_rows = self.repo.discover_cola_rows()
        rates_by_key: dict[tuple[str, str, str], dict] = {}
        for row in rate_rows:
            row_side = row.get('delivery_side')
            if row_side and row_side != side:
                continue
            key = (row.get('category') or '', row.get('role') or '', row.get('experience') or '')
            rates_by_key[key] = row

        grid: list[dict] = []
        for category in LIVE_ROSTER['categories']:
            for role in LIVE_ROSTER['roles']:
                for experience in LIVE_ROSTER['experience']:
                    hit = rates_by_key.get((category, role, experience), {})
                    cost = hit.get('cost_per_hour')
                    price = hit.get('price_per_hour')
                    grid.append(
                        {
                            'category': category,
                            'role': role,
                            'experience': experience,
                            'cost_per_hour': str(cost) if cost is not None else None,
                            'price_per_hour': str(price) if price is not None else None,
                        }
                    )
        if not guard.can_view_costs():
            for row in grid:
                row['cost_per_hour'] = None
                row['price_per_hour'] = None
        return {
            'master_table': table,
            'configured': table is not None and bool(rate_rows),
            'rates': grid,
            'cola_table': cola_table,
            'cola': cola_rows,
            'delivery_side': side,
            'can_edit': self.repo.table_exists('pt', 'master_cost_rate'),
            'cola_can_edit': ColaRuleRepository(self.session).schema_ok() if cola_table == 'cola_rule' else False,
            'read_only': not self.repo.table_exists('pt', 'master_cost_rate'),
            'financial_costs_visible': guard.can_view_costs(),
        }

    def approval_policy(self) -> dict:
        self.authorize()
        gov = self.repo.governance_snapshot()
        verified_rows: list[dict] = []
        if gov.get('active') and gov.get('bands'):
            for band in sorted(gov['bands'], key=lambda b: (b.get('priority') or 0, str(b.get('band_id')))):
                revenue = self._format_revenue_band(band)
                gm = self._format_gm_band(normalize_governance_band(band))
                sequence = self._format_approver_sequence(band.get('approver_sequence') or [])
                verified_rows.append(
                    {
                        'opportunity_value': revenue,
                        'gm_condition': gm,
                        'sequence': sequence,
                        'source': 'sql_governance',
                    }
                )
        return {
            'value_basis': 'Salesforce opportunity amount in USD. Exactly $250,000 and $1,000,000 use the middle band.',
            'reference_bands': REFERENCE_APPROVAL_BANDS,
            'verified_bands': verified_rows,
            'governance_active': bool(gov.get('active')),
            'governance_versions': gov.get('versions') or [],
            'delivery_margins': REFERENCE_DELIVERY_MARGINS,
            'read_only': True,
            'discrepancy_note': (
                None
                if verified_rows
                else 'No active pt.governance_version band rows verified; showing reference requirements only.'
            ),
        }

    def vertical_gm_master(self) -> dict:
        from price_track.repositories.vertical_gm import VerticalGmRepository

        repo = VerticalGmRepository(self.session)
        if not repo.table_ok():
            return {
                'rows': [],
                'read_only': True,
                'master_configured': False,
                'roster_unverified': True,
            }
        can_edit = self.repo.active_admin_role(self.principal.user_id) or self.access_control.user_has_permission(
            self.principal.user_id,
            PRICING_ADMIN_WRITE,
        )
        return {
            'rows': repo.roster_payload(),
            'read_only': not can_edit,
            'can_edit': can_edit,
            'master_configured': bool(repo.active_ratios()),
            'roster_unverified': False,
            'derivation_note': 'Synthetic development ratios for MVP — not company policy',
        }

    def regional_cola_master(self) -> dict:
        """Authoritative COLA master for Renewal Review (all authenticated personas)."""
        from price_track.repositories.cola_rules import ColaRuleRepository

        cola = ColaRuleRepository(self.session)
        if not cola.schema_ok():
            return {'rules': [], 'read_only': True, 'master_configured': False}
        catalog = cola.active_rules_catalog()
        rules = [
            {
                'region': row['region'],
                'pct': row.get('cola_pct'),
                'by': row.get('set_by'),
                'cola_rule_id': row.get('cola_rule_id'),
                'rule_version': row.get('rule_version'),
                'effective_from': row.get('effective_from'),
                'effective_to': row.get('effective_to'),
                'effective': row.get('effective_from'),
                'annual': None,
            }
            for row in catalog
        ]
        return {'rules': rules, 'read_only': True, 'master_configured': True}

    def resolve_cola_for_case_region(self, case_region: str | None) -> dict | None:
        from price_track.repositories.cola_rules import ColaRuleRepository

        repo = ColaRuleRepository(self.session)
        ref = repo.resolve_region_ref(case_region)
        if not ref:
            return None
        rule = repo.active_rule(ref)
        if not rule:
            return None
        return ColaRuleRepository._public_row(rule)

    def data_import(self) -> dict:
        self.authorize()
        facts = self.repo.integration_facts()
        return {
            'salesforce_database': self.settings.project_track_database,
            'price_track_database': self.settings.price_track_database,
            'status': 'read_only',
            'import_trigger_available': False,
            **facts,
        }

    def system_status(self, *, db_health: dict | None) -> dict:
        self.authorize()
        master_table, rate_rows = self.repo.discover_master_rate_rows()
        components: list[dict[str, str]] = [
            {
                'component': 'FastAPI backend',
                'status': 'Connected — application health OK',
                'kind': 'Live connection',
            },
        ]
        pt_status = 'Unavailable'
        sf_status = 'Unavailable'
        if db_health:
            pt_status = 'Connected' if db_health.get('databases', {}).get('price_track') == 'ok' else 'Unavailable'
            sf_status = 'Connected' if db_health.get('databases', {}).get('project_track') == 'ok' else 'Unavailable'
        components.extend(
            [
                {
                    'component': 'PriceTrack_Dev SQL Server',
                    'status': pt_status,
                    'kind': 'Live connection',
                },
                {
                    'component': 'sandbox_project-track Salesforce source',
                    'status': sf_status,
                    'kind': 'Live connection',
                },
                {
                    'component': 'Pricing master data',
                    'status': (
                        f'Configured ({master_table})'
                        if master_table and rate_rows
                        else 'Unconfigured — no verified rate master table rows'
                    ),
                    'kind': 'Configuration',
                },
                {
                    'component': 'Project Track handoff',
                    'status': 'Out of scope for this delivery',
                    'kind': '—',
                },
                {
                    'component': 'Notifications',
                    'status': 'In-app only; no email delivery',
                    'kind': 'Configuration',
                },
            ]
        )
        return {'components': components, 'read_only': True}

    def audit(self, *, limit: int = 80) -> dict:
        self.authorize()
        events = self.repo.audit_events(limit=limit)
        return {'events': events, 'read_only': True, 'export_supported': False}

    @staticmethod
    def _inclusive_flag(band: dict, key: str, default: bool) -> bool:
        return inclusive_bit(band.get(key) if key in band else None, default)

    @staticmethod
    def _format_approver_sequence(role_keys: list[str]) -> str:
        labels = [ROLE_LABELS.get(key, key.replace('_', ' ').title()) for key in role_keys]
        return ' → '.join(labels) if labels else '—'

    @staticmethod
    def _format_revenue_band(band: dict) -> str:
        rmin = band.get('revenue_min')
        rmax = band.get('revenue_max')
        if rmin is None and rmax is None:
            return 'Unbounded'
        if rmin is not None and rmax is None:
            min_inc = AdministrationService._inclusive_flag(band, 'min_inclusive', True)
            prefix = 'Above' if not min_inc else 'From'
            return f'{prefix} ${int(rmin):,}'
        if rmin is None and rmax is not None:
            max_inc = AdministrationService._inclusive_flag(band, 'max_inclusive', True)
            return f'Below ${int(rmax):,}' if not max_inc else f'At or below ${int(rmax):,}'
        return f'${int(rmin):,}–${int(rmax):,}'

    @staticmethod
    def _format_gm_band(band: dict) -> str:
        gmin = band.get('gm_min')
        gmax = band.get('gm_max')
        if gmin is None and gmax is None:
            return 'Any GM'
        if gmin is not None and gmax is None:
            inclusive = AdministrationService._inclusive_flag(band, 'gm_min_inclusive', True)
            op = '≥' if inclusive else '>'
            return f'GM {op} {float(gmin) * 100:.0f}%'
        if gmin is None and gmax is not None:
            inclusive = AdministrationService._inclusive_flag(band, 'gm_max_inclusive', True)
            op = '≤' if inclusive else '<'
            return f'GM {op} {float(gmax) * 100:.0f}%'
        return f'GM {float(gmin) * 100:.0f}%–{float(gmax) * 100:.0f}%'


def administration_access_for_header(session, principal) -> bool:
    """Non-throwing check for showing Administration entry point."""
    repo = AdministrationRepository(session)
    access = AccessControlRepository(session)
    if access.user_has_permission(principal.user_id, PRICING_ADMIN_READ):
        return True
    if access.user_has_permission(principal.user_id, PRICING_ADMIN_WRITE):
        return True
    return repo.active_admin_role(principal.user_id)