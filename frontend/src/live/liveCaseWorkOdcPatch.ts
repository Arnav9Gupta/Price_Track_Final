import type { AppDatabase, OdcRow } from '../domain/types';
import { latest } from '../domain/permissions';
import { findCase } from '../preview/previewActions';
import { clone } from '../domain/format';

/** Update committed Additional Costs on the working draft version in local case state — never resource rows. */
export function patchWorkingDraftOdcInDb(db: AppDatabase, caseId: string, odc: OdcRow[]): AppDatabase {
  const c = findCase(db, caseId);
  if (!c) return db;
  const working = latest(c);
  const vs = c.vs.map((v) => (v.n === working.n ? { ...v, odc: clone(odc) } : v));
  return {
    ...db,
    cases: db.cases.map((row) => (row.id === caseId ? { ...c, vs } : row)),
  };
}