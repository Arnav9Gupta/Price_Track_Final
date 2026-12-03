/** Utilization vs prior SOW — prototype formula (Extra Hours / 40 h resource equivalent). */

export type UtilizationInputs = {
  contractedWeeklyHours: number | null;
  actualWeeklyHours: number | null;
};

export type UtilizationView = {
  contractedWeeklyHours: number | null;
  actualWeeklyHours: number | null;
  extraHours: number | null;
  extraResources: number | null;
  status: 'unavailable' | 'within' | 'review';
  roundingTbc: boolean;
  decision: string;
  costTreatment: string;
};

export function computeUtilization(inputs: UtilizationInputs): UtilizationView {
  const sow = inputs.contractedWeeklyHours;
  const actual = inputs.actualWeeklyHours;
  const sowKnown = sow != null && Number.isFinite(sow);
  const actualKnown = actual != null && Number.isFinite(actual);
  if (!sowKnown || !actualKnown) {
    return {
      contractedWeeklyHours: sowKnown ? sow : null,
      actualWeeklyHours: actualKnown ? actual : null,
      extraHours: null,
      extraResources: null,
      status: 'unavailable',
      roundingTbc: false,
      decision: 'Utilization review pending verified SOW and actual hours.',
      costTreatment: 'Pending utilization comparison',
    };
  }
  const extraHours = Math.max(0, actual - sow);
  const extraResources = extraHours / 40;
  const within = extraHours === 0;
  return {
    contractedWeeklyHours: sow,
    actualWeeklyHours: actual,
    extraHours,
    extraResources,
    status: within ? 'within' : 'review',
    roundingTbc: extraResources > 0 && !Number.isInteger(extraResources),
    decision: within
      ? 'No change to the existing cost. Regional COLA applies automatically.'
      : `Tech COE alerted: review adding ${extraResources} additional resource equivalent${extraResources === 1 ? '' : 's'}.`,
    costTreatment: 'Existing cost stays unchanged until a resource-plan change is saved.',
  };
}