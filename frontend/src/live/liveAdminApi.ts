import { api } from '../services/liveApiAdapter';

export type AdministrationMeta = {
  areas: string[];
  can_edit: boolean;
  read_only: boolean;
};

export type UsersAccessPayload = {
  financial_permission_keys: string[];
  financial_keys_unverified: boolean;
  can_edit?: boolean;
  users: {
    user_id: string;
    name: string;
    email: string;
    role: string;
    role_keys: string[];
    scope: string;
    financial_permission: 'granted' | 'not_granted' | 'never_hr';
  }[];
};

export type AssignmentsPayload = {
  can_edit?: boolean;
  tech_coe_candidates?: { user_id: string; name: string }[];
  bu_head_candidates?: { user_id: string; name: string }[];
  cases: {
    case_id: string;
    case_display_id: string | null;
    proposal_number: number | null;
    tech_coe_name: string | null;
    bu_head_name: string | null;
    client_partner_name: string | null;
    sales_name: string | null;
  }[];
  read_only: boolean;
};

export type PricingMasterPayload = {
  master_table: string | null;
  configured: boolean;
  can_edit?: boolean;
  cola_can_edit?: boolean;
  delivery_side?: string;
  rates: {
    category: string;
    role: string;
    experience: string;
    cost_per_hour: string | null;
    price_per_hour?: string | null;
  }[];
  cola_table: string | null;
  cola: {
    region: string | null;
    cola_pct: number | null;
    set_by: string;
    cola_rule_id?: string | null;
    rule_version?: number | null;
    effective_from?: string | null;
    effective_to?: string | null;
  }[];
  read_only: boolean;
};

export type ApprovalPolicyPayload = {
  value_basis: string;
  reference_bands: { opportunity_value: string; gm_condition: string; sequence: string; source: string }[];
  verified_bands: { opportunity_value: string; gm_condition: string; sequence: string; source: string }[];
  governance_active: boolean;
  delivery_margins: {
    location: string;
    cm_target_pct: number;
    expected_gm_pct: number;
    source: string;
  }[];
  read_only: boolean;
  discrepancy_note: string | null;
};

export type DataImportPayload = {
  salesforce_database: string;
  price_track_database: string;
  status: string;
  import_trigger_available: boolean;
  salesforce_opportunity_rows: number | null;
  pricing_case_rows: number | null;
  import_log_table: string | null;
  last_import_at: string | null;
};

export type SystemStatusPayload = {
  components: { component: string; status: string; kind: string }[];
  read_only: boolean;
};

export type AuditPayload = {
  events: {
    occurred_at: string | null;
    case_display_id: string | null;
    actor_name: string | null;
    event_type: string | null;
    detail: Record<string, unknown>;
  }[];
  read_only: boolean;
  export_supported: boolean;
};

export async function fetchAdministrationAccess(): Promise<boolean> {
  const body = (await api('/administration/access')) as { allowed?: boolean };
  return !!body.allowed;
}

export async function fetchAdministrationMeta(): Promise<AdministrationMeta> {
  return (await api('/administration/meta')) as AdministrationMeta;
}

export async function fetchUsersAccess(): Promise<UsersAccessPayload> {
  return (await api('/administration/users-access')) as UsersAccessPayload;
}

export async function fetchAssignments(): Promise<AssignmentsPayload> {
  return (await api('/administration/assignments')) as AssignmentsPayload;
}

export async function fetchPricingMaster(deliverySide: 'Onshore' | 'Offshore' = 'Onshore'): Promise<PricingMasterPayload> {
  return (await api(`/administration/pricing-master?delivery_side=${encodeURIComponent(deliverySide)}`)) as PricingMasterPayload;
}

export type RegionalColaMasterPayload = {
  rules: {
    region: string;
    pct: number | null;
    by: string;
    effective?: string | null;
    annual?: string | null;
    cola_rule_id?: string | null;
    rule_version?: number | null;
    effective_from?: string | null;
    effective_to?: string | null;
  }[];
  read_only: boolean;
  master_configured?: boolean;
};

export async function fetchRegionalColaMaster(): Promise<RegionalColaMasterPayload> {
  return (await api('/administration/regional-cola')) as RegionalColaMasterPayload;
}

export type VerticalGmMasterRow = {
  project_vertical: string;
  onshore_gm_ratio: number | null;
  offshore_gm_ratio: number | null;
  overall_gm_ratio: number | null;
  vertical_gm_ratio_id?: string | null;
  configured: boolean;
};

export type VerticalGmMasterPayload = {
  rows: VerticalGmMasterRow[];
  read_only: boolean;
  can_edit: boolean;
  master_configured: boolean;
  roster_unverified?: boolean;
  derivation_note?: string | null;
};

export async function fetchVerticalGmMaster(): Promise<VerticalGmMasterPayload> {
  return (await api('/administration/vertical-gm')) as VerticalGmMasterPayload;
}

export async function saveVerticalGmMaster(
  rows: Array<{
    project_vertical: string;
    onshore_gm_ratio: number;
    offshore_gm_ratio: number;
    overall_gm_ratio: number;
  }>,
) {
  return api('/administration/vertical-gm', {
    method: 'PUT',
    body: JSON.stringify({ rows }),
  });
}

export async function saveFinancialPermissions(
  updates: { user_id: string; granted: boolean }[],
): Promise<unknown> {
  return api('/administration/users-access/financial-permissions', {
    method: 'PUT',
    body: JSON.stringify({ updates }),
  });
}

export async function saveAssignments(
  rows: { case_id: string; tech_coe_user_id?: string | null; bu_head_user_id?: string | null }[],
  confirmPending = false,
): Promise<unknown> {
  return api('/administration/assignments', {
    method: 'PUT',
    body: JSON.stringify({ rows, confirm_pending: confirmPending }),
  });
}

export async function saveMasterRates(
  deliverySide: 'Onshore' | 'Offshore',
  rates: { category: string; role: string; experience: string; cost_per_hour: string | null }[],
): Promise<unknown> {
  return api('/administration/pricing-master/rates', {
    method: 'PUT',
    body: JSON.stringify({ delivery_side: deliverySide, rates }),
  });
}

export async function saveColaRules(
  rules: { region: string; cola_pct: number; expected_cola_rule_id?: string | null }[],
): Promise<unknown> {
  return api('/administration/pricing-master/cola', {
    method: 'PUT',
    body: JSON.stringify({ rules }),
  });
}

export async function fetchApprovalPolicy(): Promise<ApprovalPolicyPayload> {
  return (await api('/administration/approval-policy')) as ApprovalPolicyPayload;
}

export async function fetchDataImport(): Promise<DataImportPayload> {
  return (await api('/administration/data-import')) as DataImportPayload;
}

export async function fetchSystemStatus(): Promise<SystemStatusPayload> {
  return (await api('/administration/system-status')) as SystemStatusPayload;
}

export async function fetchAuditLog(): Promise<AuditPayload> {
  return (await api('/administration/audit')) as AuditPayload;
}