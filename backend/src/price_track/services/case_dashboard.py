"""Assemble dashboard context for live opportunity cards without per-case N+1 HTTP."""
from uuid import UUID

from fastapi import HTTPException

from price_track.repositories.case_dashboard import CaseDashboardRepository
from price_track.repositories.cases import CaseRepository
from price_track.schemas.cases import CaseDashboardContext
from price_track.services.financial import FinancialService


class CaseDashboardService:
    def __init__(self, session, principal):
        self.session = session
        self.principal = principal
        self.repo = CaseDashboardRepository(session)

    def list_context(self, *, offset: int = 0, limit: int = 100) -> list[CaseDashboardContext]:
        rows = CaseRepository(self.session).list(offset, limit)
        case_ids = [row['case_id'] for row in rows]
        assignments = self.repo.list_assignment_names(case_ids)
        drafts = self.repo.list_draft_meta(case_ids)
        versions = self.repo.list_latest_versions(case_ids)
        approved_quotes = self.repo.list_approved_quote_revenue(case_ids)
        financial = FinancialService(self.session, self.principal)

        contexts: list[CaseDashboardContext] = []
        for row in rows:
            cid = row['case_id']
            key = str(cid).lower()
            assign = assignments.get(key, {})
            draft = drafts.get(key, {})
            version = versions.get(key, {})
            approved = approved_quotes.get(key, {})
            revenue = None
            try:
                preview = financial.preview(cid)
                revenue = preview.provisional_total_revenue
            except HTTPException:
                revenue = None
            except Exception:
                revenue = None
            contexts.append(
                CaseDashboardContext(
                    case_id=cid,
                    draft_vertical=(draft.get('vertical') or None),
                    draft_currency_code=(draft.get('currency_code') or None),
                    draft_updated_at=draft.get('updated_at'),
                    tech_coe_estimator=assign.get('tech_coe_estimator'),
                    client_partner=assign.get('client_partner'),
                    bu_head=assign.get('bu_head'),
                    latest_version_number=version.get('version_number'),
                    latest_version_status=version.get('version_status'),
                    provisional_total_revenue=revenue,
                    approved_quote_total_revenue=approved.get('total_revenue'),
                    approved_quote_version_number=approved.get('version_number'),
                )
            )
        return contexts