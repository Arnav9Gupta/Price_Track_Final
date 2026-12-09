import type { OdcRow } from '../domain/types';
import type { ApiAdditionalCost } from './apiTypes';
import { LIVE_ODC_ITEMS, liveOdcDefaults } from './liveOdc';

export const PT5B_ODC_ORDER = ['PT5B_1', 'PT5B_2', 'PT5B_3', 'PT5B_4'] as const;

const LIVE_LABEL_ALIASES: Record<string, string> = {
  'Leadership Oversight': 'Leadership Oversight Costs',
  'Billing & Invoicing Costs': 'Billing and Invoicing Cost',
  'Organization Wide Costs': 'Organization-Wide Costs',
};

function normalizeItemLabel(item: string): string {
  const trimmed = item.trim();
  return LIVE_LABEL_ALIASES[trimmed] ?? trimmed;
}

/** Ensure PT5B cost_type_id is present before PUT /draft/additional-costs. */
export function attachPt5bCostTypeIds(staged: OdcRow[], catalog: ApiAdditionalCost[]): OdcRow[] {
  const byCode = new Map(catalog.map((row) => [row.cost_code, row]));
  const byName = new Map(
    catalog.map((row) => [(row.cost_item_name ?? '').trim().toLowerCase(), row]),
  );
  const template = liveOdcDefaults();

  return staged.map((row, index) => {
    if (row.costTypeId) return row;
    const code = PT5B_ODC_ORDER[index] ?? row.category;
    let match = code ? byCode.get(code) : undefined;
    if (!match) {
      const normalized = normalizeItemLabel(row.item).toLowerCase();
      match =
        byName.get(normalized) ??
        byName.get(template[index]?.item.toLowerCase() ?? '') ??
        byCode.get(PT5B_ODC_ORDER[index] ?? '');
    }
    if (!match?.cost_type_id) return row;
    return {
      ...row,
      costTypeId: match.cost_type_id,
      category: match.cost_code ?? row.category,
      item: match.cost_item_name ?? template[index]?.item ?? row.item,
      notes: row.notes || match.fixed_notes || template[index]?.notes || row.notes,
    };
  });
}

/** Prefer live PT5B labels (four business items) over preview ODC_ITEMS when catalog exists. */
export function mapAdditionalCostsWithCatalog(rows: ApiAdditionalCost[]): OdcRow[] {
  const defaults = liveOdcDefaults();
  if (!rows.length) return defaults;
  const byCode = new Map(rows.map((r) => [r.cost_code, r]));
  return defaults.map((d, index) => {
    const row =
      byCode.get(PT5B_ODC_ORDER[index] ?? '') ??
      byCode.get(d.category ?? '') ??
      rows[index];
    if (!row?.cost_type_id) return { ...d };
    return {
      ...d,
      item: row.cost_item_name ?? d.item,
      category: row.cost_code,
      costTypeId: row.cost_type_id,
      quantity: row.quantity != null && row.quantity !== '' ? String(row.quantity) : '',
      unitCost: row.unit_cost != null && row.unit_cost !== '' ? String(row.unit_cost) : '',
      months: row.months != null && row.months !== '' ? String(row.months) : '',
      notes: row.fixed_notes ?? d.notes,
    };
  });
}