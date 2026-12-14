"""Working-draft COLA, discount, and vertical GM context (Salesforce + pt master)."""
from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from sqlalchemy import text

from price_track.domain.cola_pct import interpret_stored_cola_pct
from price_track.domain.opportunity_rate_card import (
    is_renewal_rate_card,
    map_salesforce_opportunity_type_to_rate_card,
)
from price_track.repositories.cola_rules import ColaRuleRepository
from price_track.repositories.opportunities import OpportunityReader
from price_track.domain.project_vertical_resolution import (
    fin07_missing_master_blocker,
    fin07_missing_vertical_blocker,
    resolve_project_vertical,
)
from price_track.repositories.vertical_gm import VerticalGmRepository, ratios_as_decimals
from price_track.services.renewal_cola_snapshot import RenewalColaSnapshotService


def _empty_draft_context() -> dict:
    return {
        'is_renewal': False,
        'cola_fraction': None,
        'discount_fraction': Decimal(0),
        'project_vertical': None,
        'project_vertical_source': None,
        'gm_ratios': None,
        'context_blockers': [],
        'context_warnings': [],
        'opportunity_type': None,
        'opportunity_region': None,
        'rate_card_type': None,
    }


def scenario_financial_snapshot_from_row(stored: dict | None) -> dict | None:
    """Frozen scenario COLA/GM when scenario_result snapshot columns are populated."""
    if not stored:
        return None
    if stored.get('is_renewal_snapshot') is None and stored.get('cola_fraction_snapshot') is None:
        return None
    gm = None
    if any(stored.get(k) is not None for k in (
        'onshore_gm_ratio_snapshot',
        'offshore_gm_ratio_snapshot',
        'overall_gm_ratio_snapshot',
    )):
        gm = {
            'onshore': _decimal_or_none(stored.get('onshore_gm_ratio_snapshot')),
            'offshore': _decimal_or_none(stored.get('offshore_gm_ratio_snapshot')),
            'overall': _decimal_or_none(stored.get('overall_gm_ratio_snapshot')),
        }
    return {
        'is_renewal': bool(stored.get('is_renewal_snapshot')),
        'cola_fraction': _decimal_or_none(stored.get('cola_fraction_snapshot')),
        'discount_fraction': Decimal(0),
        'project_vertical': stored.get('project_vertical_snapshot'),
        'gm_ratios': gm,
        'context_blockers': [],
        'context_warnings': ['Scenario financial context restored from capture-time snapshot'],
        'opportunity_type': None,
        'opportunity_region': None,
        'rate_card_type': None,
    }


def snapshot_context_for_persist(ctx: dict) -> dict:
    """Payload for pt.scenario_result financial snapshot columns."""
    ratios = ctx.get('gm_ratios') or {}
    return {
        'is_renewal_snapshot': 1 if ctx.get('is_renewal') else 0,
        'cola_fraction_snapshot': ctx.get('cola_fraction'),
        'project_vertical_snapshot': ctx.get('project_vertical'),
        'onshore_gm_ratio_snapshot': ratios.get('onshore'),
        'offshore_gm_ratio_snapshot': ratios.get('offshore'),
        'overall_gm_ratio_snapshot': ratios.get('overall'),
    }


def resolve_draft_financial_context(
    price_session,
    case_id: UUID,
    draft_id: UUID,
    *,
    opportunity_reader: OpportunityReader | None = None,
    use_live_master_cola: bool = True,
) -> dict:
    """
    Authoritative context for current working draft previews.
    Renewal COLA resolves from Salesforce region → pt.cola_rule (not version_cola).
    """
    if not hasattr(price_session, 'execute'):
        return _empty_draft_context()

    meta = price_session.execute(
        text(
            '''
        SELECT wd.discount_pct, wd.vertical, pc.opportunity_id
        FROM pt.working_draft AS wd
        INNER JOIN pt.pricing_case AS pc ON pc.case_id = wd.case_id
        WHERE wd.draft_id = :draft AND pc.case_id = :case
        '''
        ),
        {'draft': str(draft_id), 'case': str(case_id)},
    ).mappings().first()

    ctx = _empty_draft_context()
    if not meta:
        ctx['context_blockers'].append('FIN-COLA: working draft metadata unavailable')
        return ctx

    draft_vertical = (meta or {}).get('vertical')
    discount = (meta or {}).get('discount_pct')
    ctx['discount_fraction'] = Decimal(str(discount)) if discount is not None else Decimal(0)

    opportunity_id = (meta or {}).get('opportunity_id')
    opportunity = None
    if opportunity_reader and opportunity_id:
        matches = opportunity_reader.list_by_opportunity_ids([str(opportunity_id)])
        opportunity = matches[0] if matches else None

    gm_repo = VerticalGmRepository(price_session)
    project_vertical, vertical_source = resolve_project_vertical(
        draft_vertical=draft_vertical,
        salesforce_sub_vertical=(opportunity or {}).get('sub_vertical'),
        resolve_master=gm_repo.resolve,
    )
    ctx['project_vertical'] = project_vertical
    ctx['project_vertical_source'] = vertical_source
    gm_row = gm_repo.resolve(project_vertical)
    ctx['gm_ratios'] = ratios_as_decimals(gm_row)
    if project_vertical is None:
        ctx['context_blockers'].append(fin07_missing_vertical_blocker())
    elif gm_row is None:
        ctx['context_blockers'].append(fin07_missing_master_blocker(project_vertical))

    if opportunity_id and not opportunity:
        ctx['context_blockers'].append(
            f'FIN-COLA: opportunity {opportunity_id!r} not found in sandbox_project-track'
        )

    if opportunity:
        rate_card, source_type, unmapped = map_salesforce_opportunity_type_to_rate_card(
            opportunity.get('opportunity_type'),
        )
        ctx['opportunity_type'] = source_type
        ctx['opportunity_region'] = opportunity.get('region')
        ctx['rate_card_type'] = rate_card
        if unmapped:
            ctx['context_warnings'].append(
                f'Unmapped Salesforce opportunity type {source_type!r}; COLA treated as non-Renewal'
            )
        ctx['is_renewal'] = is_renewal_rate_card(rate_card)
    elif not opportunity_id:
        ctx['context_warnings'].append('Pricing case has no opportunity_id; COLA not applied')

    if not ctx['is_renewal']:
        return ctx

    snap_svc = RenewalColaSnapshotService(
        price_session,
        opportunity_reader=opportunity_reader,
    )
    capture_stage = snap_svc.capture_eligible_if_missing(case_id)
    snap_fraction = snap_svc.resolve_fraction(case_id)
    if snap_fraction is not None:
        ctx['cola_fraction'] = snap_fraction
        return ctx

    if capture_stage:
        ctx['context_blockers'].append(f'FIN-COLA: {capture_stage}')
    else:
        ctx['context_blockers'].append(
            'FIN-COLA: no captured working-draft Regional COLA snapshot for this renewal version',
        )
    if use_live_master_cola:
        cola_repo = ColaRuleRepository(price_session)
        region = ctx.get('opportunity_region')
        ref = cola_repo.resolve_region_ref(region)
        if not ref:
            if not any('region_ref' in b for b in ctx['context_blockers']):
                ctx['context_blockers'].append(
                    f'FIN-COLA: no regional COLA configuration for opportunity region {region!r}',
                )
        else:
            rule = cola_repo.active_rule(ref)
            if not rule or rule.get('cola_pct') is None:
                if not any('active COLA master' in b for b in ctx['context_blockers']):
                    ctx['context_blockers'].append(f'FIN-COLA: no active COLA rule for region_ref {ref!r}')
            else:
                _, _, invalid, reason = interpret_stored_cola_pct(rule.get('cola_pct'))
                if invalid and not any('master invalid' in b for b in ctx['context_blockers']):
                    ctx['context_blockers'].append(f'FIN-COLA: invalid stored COLA for {ref!r}: {reason}')
    return ctx


def resolve_scenario_financial_context(
    price_session,
    case_id: UUID,
    draft_id: UUID,
    stored_result: dict | None,
    *,
    opportunity_reader: OpportunityReader | None = None,
) -> dict:
    frozen = scenario_financial_snapshot_from_row(stored_result)
    if frozen:
        discount = (stored_result or {}).get('discount_pct')
        frozen['discount_fraction'] = Decimal(str(discount)) if discount is not None else Decimal(0)
        vertical = frozen.get('project_vertical')
        if vertical and not frozen.get('gm_ratios'):
            gm_row = VerticalGmRepository(price_session).resolve(vertical)
            frozen['gm_ratios'] = ratios_as_decimals(gm_row)
        return frozen
    return resolve_draft_financial_context(
        price_session,
        case_id,
        draft_id,
        opportunity_reader=opportunity_reader,
        use_live_master_cola=True,
    )


def _decimal_or_none(value) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))