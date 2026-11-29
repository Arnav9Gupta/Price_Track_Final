import type { PricingCase } from '../domain/types';
import type { LiveCaseBundle } from '../context/AppDataContext';
import {
  fetchAdditionalCosts,
  fetchAgreementStatus,
  fetchApprovalHistory,
  fetchApprovalReadiness,
  fetchFinancialSummary,
  fetchPricingCase,
  fetchDraftRevision,
  fetchResources,
  fetchVersions,
} from '../services/liveApiAdapter';
import type {
  ApiAdditionalCost,
  ApiFinancialPreview,
  ApiOpportunity,
  ApiPricingCase,
  ApiPricingVersion,
  ApiResource,
} from './apiTypes';
import { enrichCaseFromWorkspace, mapDashboardCase } from './liveMappers';

async function asList<T>(value: unknown): Promise<T[]> {
  return Array.isArray(value) ? (value as T[]) : [];
}

export async function hydratePricingCase(
  caseId: string,
  oppIndex: Map<string, ApiOpportunity>,
): Promise<{ pricingCase: PricingCase; bundle: LiveCaseBundle }> {
  const header = (await fetchPricingCase(caseId)) as ApiPricingCase;
  const opp = oppIndex.get(header.opportunity_id) ?? null;
  const base = mapDashboardCase(header, opp);

  const [on, off, costs, financial, versions, draftRevision, readiness, history] = await Promise.all([
    asList<ApiResource>(await fetchResources(caseId, 'Onshore')),
    asList<ApiResource>(await fetchResources(caseId, 'Offshore')),
    asList<ApiAdditionalCost>(await fetchAdditionalCosts(caseId)),
    fetchFinancialSummary(caseId).catch(() => null),
    asList<ApiPricingVersion>(await fetchVersions(caseId)),
    fetchDraftRevision(caseId).catch(() => null),
    fetchApprovalReadiness(caseId).catch(() => null),
    fetchApprovalHistory(caseId).catch(() => null),
  ]);

  const fin = (financial ?? null) as ApiFinancialPreview | null;
  const pricingCase = enrichCaseFromWorkspace(base, {
    on,
    off,
    costs,
    versions,
    financial: fin,
    opp,
  });

  let agreementStatus: Record<string, unknown> | null = null;
  const topVersion = versions[0];
  if (topVersion?.version_id) {
    agreementStatus = (await fetchAgreementStatus(caseId, topVersion.version_id).catch(() => null)) as Record<
      string,
      unknown
    > | null;
  }

  const draft = draftRevision as { current_revision?: string } | null;

  const historyRows = Array.isArray(history) ? history : [];

  return {
    pricingCase,
    bundle: {
      draftRevision: draft?.current_revision ?? null,
      financial: fin as Record<string, unknown> | null,
      approvalReadiness: (readiness ?? null) as Record<string, unknown> | null,
      approvalHistory: historyRows,
      agreementStatus,
      versions,
    },
  };
}