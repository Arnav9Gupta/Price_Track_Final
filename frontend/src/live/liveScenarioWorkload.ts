export type ScenarioWorkload = {
  peopleRoleRequirements: number | null;
  effortPersonMonths: number | null;
  longestDurationMonths: number | null;
};

export function workloadFromCompareSide(side: Record<string, unknown> | undefined): ScenarioWorkload {
  const resources = side?.resources;
  if (!Array.isArray(resources) || !resources.length) {
    return { peopleRoleRequirements: null, effortPersonMonths: null, longestDurationMonths: null };
  }
  let people = 0;
  let effort = 0;
  let longest = 0;
  let sawPeople = false;
  let sawMonths = false;
  for (const row of resources) {
    if (!row || typeof row !== 'object') continue;
    const p = Number((row as { people?: unknown }).people);
    const m = Number((row as { months?: unknown }).months);
    if (Number.isFinite(p)) {
      people += p;
      sawPeople = true;
      if (Number.isFinite(m)) effort += p * m;
    }
    if (Number.isFinite(m)) {
      sawMonths = true;
      if (m > longest) longest = m;
    }
  }
  return {
    peopleRoleRequirements: sawPeople ? people : null,
    effortPersonMonths: sawPeople ? effort : null,
    longestDurationMonths: sawMonths ? longest : null,
  };
}

export function workloadDifference(
  left: ScenarioWorkload,
  right: ScenarioWorkload,
  key: keyof ScenarioWorkload,
): string {
  const a = left[key];
  const b = right[key];
  if (a == null || b == null) return '—';
  const d = b - a;
  if (Math.abs(d) < 1e-9) return 'No change';
  return (d > 0 ? '↑ ' : '↓ ') + String(Math.abs(d));
}