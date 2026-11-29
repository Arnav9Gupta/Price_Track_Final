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
import { enrichCaseFromWorkspace, mapDashboardCase, parseResourceList } from './liveMappers';

export async function hydratePricingCase(
  caseId: string,
  oppIndex: Map<string, ApiOpportunity>,
): Promise<{ pricingCase: PricingCase; bundle: LiveCaseBundle }> {
  const header = (await fetchPricingCase(caseId)) as ApiPricingCase;
  const opp = oppIndex.get(header.opportunity_id) ?? null;
  const base = mapDashboardCase(header, opp);

  const [onRaw, offRaw, costsRaw, financial, versionsRaw, draftRevision, readiness, history] = await Promise.all([
    fetchResources(caseId, 'Onshore'),
    fetchResources(caseId, 'Offshore'),
    fetchAdditionalCosts(caseId),
    fetchFinancialSummary(caseId).catch(() => null),
    fetchVersions(caseId),
    fetchDraftRevision(caseId).catch(() => null),
    fetchApprovalReadiness(caseId).catch(() => null),
    fetchApprovalHistory(caseId).catch(() => null),
  ]);

  const on = parseResourceList(onRaw);
  const off = parseResourceList(offRaw);
  const costs = Array.isArray(costsRaw) ? (costsRaw as ApiAdditionalCost[]) : [];
  const versions = Array.isArray(versionsRaw) ? (versionsRaw as ApiPricingVersion[]) : [];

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

  const draft = draftRevision as {
    current_revision?: string;
    draft_status?: string;
    resources_writable?: boolean;
  } | null;

  const historyRows = Array.isArray(history) ? history : [];

  return {
    pricingCase,
    bundle: {
      draftRevision: draft?.current_revision ?? null,
      draftStatus: draft?.draft_status ?? null,
      resourcesWritable: typeof draft?.resources_writable === 'boolean' ? draft.resources_writable : null,
      financial: fin as Record<string, unknown> | null,
      approvalReadiness: (readiness ?? null) as Record<string, unknown> | null,
      approvalHistory: historyRows,
      agreementStatus,
      versions,
    },
  };
}