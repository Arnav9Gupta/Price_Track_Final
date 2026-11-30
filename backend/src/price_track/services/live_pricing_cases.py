"""Combine PriceTrack_Dev pricing cases with Project Track Salesforce opportunities."""
from uuid import UUID

from price_track.repositories.cases import CaseRepository
from price_track.repositories.opportunities import OpportunityReader
from price_track.schemas.cases import CaseDashboardContext, Opportunity, PricingCase, PricingCaseLiveSummary
from price_track.services.case_dashboard import CaseDashboardService
from price_track.services.opportunity_identity import normalize_opportunity_id


class LivePricingCaseService:
    def __init__(self, price_session, opportunity_reader: OpportunityReader, principal):
        self.cases = CaseRepository(price_session)
        self.opportunities = opportunity_reader
        self.dashboard = CaseDashboardService(price_session, principal)

    def list_summaries(self, *, offset: int = 0, limit: int = 100) -> list[PricingCaseLiveSummary]:
        case_rows = [dict(row) for row in self.cases.list(offset, limit)]
        opportunity_ids = [row.get("opportunity_id") for row in case_rows if row.get("opportunity_id")]
        opp_rows = self.opportunities.list_by_opportunity_ids(opportunity_ids)
        opp_index: dict[str, dict] = {}
        for row in opp_rows:
            key = normalize_opportunity_id(row.get("opportunity_id"))
            if key:
                opp_index[key] = row

        contexts = self.dashboard.list_context(offset=offset, limit=limit)
        ctx_by_case: dict[str, CaseDashboardContext] = {
            str(ctx.case_id).lower(): ctx for ctx in contexts
        }

        summaries: list[PricingCaseLiveSummary] = []
        for case_row in case_rows:
            case_id = case_row["case_id"]
            if not isinstance(case_id, UUID):
                case_id = UUID(str(case_id))
            opportunity_raw = None
            key = normalize_opportunity_id(case_row.get("opportunity_id"))
            if key and key in opp_index:
                opportunity_raw = opp_index[key]
            dashboard = ctx_by_case.get(str(case_id).lower())
            summaries.append(
                PricingCaseLiveSummary(
                    case=PricingCase(**{**case_row, "case_id": case_id}),
                    opportunity=Opportunity(**opportunity_raw) if opportunity_raw else None,
                    dashboard=dashboard,
                )
            )
        return summaries