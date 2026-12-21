/** Utilization vs prior SOW — weekly hours comparison (demo uses 40 h/week per FTE). */

/** Documented demo assumption when no separate approved capacity constant exists in app config. */
export const RENEWAL_WEEKLY_FTE_HOURS = 40;

export type UtilizationInputs = {
  contractedWeeklyHours: number | null;
  actualWeeklyHours: number | null;
};

export type UtilizationBand =
  | 'unavailable'
  | 'invalid_contract'
  | 'overutilized'
  | 'fully_utilized'
  | 'underutilized';

export type UtilizationView = {
  contractedWeeklyHours: number | null;
  actualWeeklyHours: number | null;
  utilizationPct: number | null;
  extraHours: number | null;
  shortfallHours: number | null;
  extraResources: number | null;
  status: UtilizationBand;
  statusLabel: string;
  roundingTbc: boolean;
  decision: string;
  costTreatment: string;
};

function finiteHours(v: unknown): number | null {
  if (v == null || v === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

export function computeUtilization(inputs: UtilizationInputs): UtilizationView {
  const sow = finiteHours(inputs.contractedWeeklyHours);
  const actual = finiteHours(inputs.actualWeeklyHours);
  const sowKnown = sow != null;
  const actualKnown = actual != null;

  if (!sowKnown || !actualKnown) {
    return {
      contractedWeeklyHours: sowKnown ? sow : null,
      actualWeeklyHours: actualKnown ? actual : null,
      utilizationPct: null,
      extraHours: null,
      shortfallHours: null,
      extraResources: null,
      status: 'unavailable',
      statusLabel: 'Data pending',
      roundingTbc: false,
      decision: 'Utilization review pending verified prior SOW and actual weekly hours.',
      costTreatment: 'Pending utilization comparison — costs and revenue are unchanged.',
    };
  }

  if (sow <= 0) {
    return {
      contractedWeeklyHours: sow,
      actualWeeklyHours: actual,
      utilizationPct: null,
      extraHours: null,
      shortfallHours: null,
      extraResources: null,
      status: 'invalid_contract',
      statusLabel: 'Invalid prior SOW hours',
      roundingTbc: false,
      decision: 'Contracted weekly hours must be greater than zero before utilization can be calculated.',
      costTreatment: 'No utilization-based cost adjustment applied.',
    };
  }

  const utilizationPct = Math.round((actual / sow) * 1000) / 10;
  if (actual > sow) {
    const extraHours = actual - sow;
    const extraResources = extraHours / RENEWAL_WEEKLY_FTE_HOURS;
    return {
      contractedWeeklyHours: sow,
      actualWeeklyHours: actual,
      utilizationPct,
      extraHours,
      shortfallHours: null,
      extraResources,
      status: 'overutilized',
      statusLabel: 'Overutilized',
      roundingTbc: extraResources > 0 && !Number.isInteger(extraResources),
      decision: `Actual hours exceed prior SOW by ${extraHours} h/week (${extraResources} additional resource equivalent at ${RENEWAL_WEEKLY_FTE_HOURS} h/week). Tech COE should review staffing.`,
      costTreatment: 'Existing cost stays unchanged until a resource-plan change is saved.',
    };
  }
  if (actual < sow) {
    const shortfall = sow - actual;
    return {
      contractedWeeklyHours: sow,
      actualWeeklyHours: actual,
      utilizationPct,
      extraHours: null,
      shortfallHours: shortfall,
      extraResources: null,
      status: 'underutilized',
      statusLabel: 'Underutilized',
      roundingTbc: false,
      decision: `Actual hours are ${shortfall} h/week below prior SOW. Review capacity planning; pricing totals are not auto-adjusted.`,
      costTreatment: 'No automatic cost reduction — utilization is informational until policy approves adjustments.',
    };
  }
  return {
    contractedWeeklyHours: sow,
    actualWeeklyHours: actual,
    utilizationPct,
    extraHours: 0,
    shortfallHours: 0,
    extraResources: 0,
    status: 'fully_utilized',
    statusLabel: 'Fully utilized',
    roundingTbc: false,
    decision: 'Actual hours match prior SOW. Regional COLA applies per renewal policy; no utilization-driven resource change.',
    costTreatment: 'Existing cost unchanged.',
  };
}