import { odcNumber, rHasInput } from '../domain/odc';
import type { OdcRow } from '../domain/types';

export type ScenarioCostPayload = {
  cost_type_id: string;
  quantity: string;
  unit_cost: string;
  months: string;
};

export type AdditionalCostsPutBody = {
  expected_revision: string;
  costs: ScenarioCostPayload[];
};

function decimalString(n: number): string {
  if (!Number.isFinite(n)) return '';
  return String(n);
}

/** Map staged UI rows to PUT /draft/additional-costs (max 4 complete tuples). */
export function validateAndBuildAdditionalCosts(staged: OdcRow[]): {
  costs: ScenarioCostPayload[];
  error: string | null;
} {
  const costs: ScenarioCostPayload[] = [];
  const typedRows = staged.filter((row) => row.costTypeId);
  const anyTypedInput = typedRows.some((row) =>
    (['quantity', 'unitCost', 'months'] as const).some((k) => rHasInput(row[k])),
  );

  for (const row of staged) {
    if (!row.costTypeId) {
      if ((['quantity', 'unitCost', 'months'] as const).some((k) => rHasInput(row[k]))) {
        return {
          costs: [],
          error: `"${row.item}" is not backed by PT5B additional-cost types on the working draft.`,
        };
      }
      continue;
    }
    const anyField = (['quantity', 'unitCost', 'months'] as const).some((k) => rHasInput(row[k]));
    if (!anyField) {
      if (!anyTypedInput && typedRows.length) {
        costs.push({
          cost_type_id: row.costTypeId,
          quantity: '0',
          unit_cost: '0',
          months: '0',
        });
      }
      continue;
    }
    const quantity = odcNumber(row.quantity);
    const unit_cost = odcNumber(row.unitCost);
    const months = odcNumber(row.months);
    if (quantity === null || unit_cost === null || months === null) {
      return { costs: [], error: 'Complete the entered values for incomplete rows.' };
    }
    costs.push({
      cost_type_id: row.costTypeId,
      quantity: decimalString(quantity),
      unit_cost: decimalString(unit_cost),
      months: decimalString(months),
    });
  }
  const keys = costs.map((c) => c.cost_type_id);
  if (keys.length !== new Set(keys).size) {
    return { costs: [], error: 'Duplicate Additional Cost type in save payload.' };
  }
  if (costs.length > 4) {
    return { costs: [], error: 'Additional Costs save accepts at most four cost types.' };
  }
  return { costs, error: null };
}