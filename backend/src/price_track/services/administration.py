"""Administration workspace assembly (read-only by default)."""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from fastapi import HTTPException

from price_track.config import get_settings
from price_track.policies.local_dev_nine_personas import is_nine_persona_email
from price_track.repositories.access_control import AccessControlRepository
from price_track.repositories.administration import AdministrationRepository
from price_track.security.case_permissions import PRICING_ADMIN_READ

ADMIN_AREAS = (
    'Users & Access',
    'Assignments',
    'Pricing Master',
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
        'gm_condition': 'GM ≥ 50%',
        'sequence': 'BU Head → Sales Lead',
        'source': 'reference',
    },
    {
        'opportunity_value': '$250,000–$1,000,000',
        'gm_condition': 'GM < 50%',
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

    def meta(self) -> dict:
        self.authorize()
        return {
            'areas': list(ADMIN_AREAS),
            'can_edit': False,
            'read_only': True,
        }

    def users_access(self) -> dict:
        self.authorize()
        financial_keys = self.repo.financial_permission_keys()
        users_out: list[dict] = []
        for row in self.repo.dev_persona_users():
            uid = row['id']
            roles = self.repo.user_roles(uid)
            primary_role = roles[0] if roles else 'unassigned'
            role_key = primary_role.lower().replace(' ', '_')
            is_hr = role_key == 'hr' or str(row.get('email', '')).lower().startswith('hr.')
            granted = False
            if not is_hr and financial_keys:
                granted = self.repo.user_has_any_permission(uid, financial_keys)
            users_out.append(
                {
                    'user_id': str(uid),
                    'name': row.get('display_name') or row.get('email'),
                    'email': row.get('email'),
                    'role': ROLE_LABELS.get(role_key, primary_role.replace('_', ' ').title()),
                    'role_keys': roles,
                    'scope': SCOPE_BY_ROLE.get(role_key, 'Signed-in development identity'),
                    'financial_permission': (
                        'never_hr'
                        if is_hr
                        else ('granted' if granted else 'not_granted')
                    ),
                }
            )
        return {
            'financial_permission_keys': financial_keys,
            'financial_keys_unverified': not bool(financial_keys),
            'users': users_out,
        }

    def assignments(self) -> dict:
        self.authorize()
        rows = []
        for row in self.repo.case_assignments_board():
            item = dict(row)
            item['case_id'] = str(item.get('case_id')) if item.get('case_id') else None
            rows.append(item)
        return {'cases': rows, 'read_only': True}

    def pricing_master(self) -> dict:
        self.authorize()
        table, rate_rows = self.repo.discover_master_rate_rows()
        cola_table, cola_rows = self.repo.discover_cola_rows()
        rates_by_key: dict[tuple[str, str, str], Decimal | None] = {}
        for row in rate_rows:
            key = (row.get('category') or '', row.get('role') or '', row.get('experience') or '')
            rates_by_key[key] = row.get('cost_per_hour')

        grid: list[dict] = []
        for category in LIVE_ROSTER['categories']:
            for role in LIVE_ROSTER['roles']:
                for experience in LIVE_ROSTER['experience']:
                    cost = rates_by_key.get((category, role, experience))
                    grid.append(
                        {
                            'category': category,
                            'role': role,
                            'experience': experience,
                            'cost_per_hour': str(cost) if cost is not None else None,
                        }
                    )
        return {
            'master_table': table,
            'configured': table is not None and bool(rate_rows),
            'rates': grid,
            'cola_table': cola_table,
            'cola': [
                {
                    'region': r.get('region'),
                    'cola_pct': float(r['cola_pct']) if r.get('cola_pct') is not None else None,
                    'set_by': r.get('set_by') or '—',
                }
                for r in cola_rows
            ],
            'read_only': True,
        }

    def approval_policy(self) -> dict:
        self.authorize()
        gov = self.repo.governance_snapshot()
        verified_rows: list[dict] = []
        if gov.get('active') and gov.get('bands'):
            for band in gov['bands']:
                revenue = self._format_revenue_band(band)
                gm = self._format_gm_band(band)
                sequence = ' → '.join(band.get('approver_sequence') or []) or '—'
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
    def _format_revenue_band(band: dict) -> str:
        rmin = band.get('revenue_min')
        rmax = band.get('revenue_max')
        if rmin is None and rmax is None:
            return 'Unbounded'
        if rmin is not None and rmax is None:
            return f'Above ${int(rmin):,}'
        if rmin is None and rmax is not None:
            return f'Below ${int(rmax):,}'
        return f'${int(rmin):,}–${int(rmax):,}'

    @staticmethod
    def _format_gm_band(band: dict) -> str:
        gmin = band.get('gm_min')
        gmax = band.get('gm_max')
        if gmin is None and gmax is None:
            return 'Any GM'
        if gmin is not None and gmax is None:
            return f'GM ≥ {float(gmin) * 100:.0f}%'
        if gmin is None and gmax is not None:
            return f'GM < {float(gmax) * 100:.0f}%'
        return f'GM {float(gmin) * 100:.0f}%–{float(gmax) * 100:.0f}%'


def administration_access_for_header(session, principal) -> bool:
    """Non-throwing check for showing Administration entry point."""
    if not is_nine_persona_email(principal.email):
        return False
    repo = AdministrationRepository(session)
    access = AccessControlRepository(session)
    if access.user_has_permission(principal.user_id, PRICING_ADMIN_READ):
        return True
    return repo.active_admin_role(principal.user_id)