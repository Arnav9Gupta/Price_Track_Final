/**
 * Generate 96 Live Mode master keys + synthetic prototype rates.
 * Mapping: Live dropdown → HTML prototype lookup (category, role) per category.
 */
import fs from 'node:fs';
import path from 'node:path';

const SIDES = ['Onshore', 'Offshore'];
const CATEGORIES = ['Analytics', 'Data Engineering', 'BI', 'AIML'];
const ROLES = ['Analyst', 'Senior Analyst', 'Lead Analyst'];
const EXPERIENCE = ['0-2 yrs', '3-5 yrs', '6-9 yrs', '10+ yrs'];

/** Live role → prototype role per category (null = no prototype reference). */
const PROTOTYPE_ROLE = {
  Analytics: {
    Analyst: 'Analyst',
    'Senior Analyst': 'Senior Analyst',
    'Lead Analyst': 'Lead Analyst',
  },
  'Data Engineering': {
    Analyst: 'Engineer',
    'Senior Analyst': 'Senior Engineer',
    'Lead Analyst': 'Architect',
  },
  BI: {
    Analyst: 'BI Developer',
    'Senior Analyst': 'BI Lead',
    'Lead Analyst': null,
  },
  AIML: {
    Analyst: 'ML Engineer',
    'Senior Analyst': 'Data Scientist',
    'Lead Analyst': 'Principal',
  },
};

const PROTOTYPE_CATEGORY = {
  AIML: 'AI/ML',
};

const PROTOTYPE_CATS = {
  Analytics: ['Analyst', 'Senior Analyst', 'Lead Analyst'],
  'Data Engineering': ['Engineer', 'Senior Engineer', 'Architect'],
  BI: ['BI Developer', 'BI Lead'],
  'AI/ML': ['ML Engineer', 'Data Scientist', 'Principal'],
};
const PROTOTYPE_EXPS = ['0–2 yrs', '3–5 yrs', '6–9 yrs', '10+ yrs'];

function prototypeRate(side, protoCat, protoRole, protoExp) {
  const rs = PROTOTYPE_CATS[protoCat];
  if (!rs) return null;
  const ri = rs.indexOf(protoRole);
  const ej = PROTOTYPE_EXPS.indexOf(protoExp);
  if (ri < 0 || ej < 0) return null;
  if (side === 'Offshore' && protoRole === 'Principal' && protoExp === '10+ yrs') return null;
  const ci = Object.keys(PROTOTYPE_CATS).indexOf(protoCat);
  const on = side === 'Onshore';
  return Math.round((on ? 48 + ri * 9 + ej * 12 + ci * 2 : 14 + ri * 3.5 + ej * 4.5 + ci * 0.5) * 100) / 100;
}

const rows = [];
const missing = [];

for (const side of SIDES) {
  for (const cat of CATEGORIES) {
    for (const role of ROLES) {
      for (const exp of EXPERIENCE) {
        const protoRole = PROTOTYPE_ROLE[cat][role];
        const protoCat = PROTOTYPE_CATEGORY[cat] ?? cat;
        const protoExp = exp.replace(/-/g, '\u2013');
        if (!protoRole) {
          missing.push({ side, cat, role, exp, reason: 'Prototype has no role for this Live combination' });
          rows.push({ side, cat, role, exp, cost: null, mapping: 'MISSING' });
          continue;
        }
        const cost = prototypeRate(side, protoCat, protoRole, protoExp);
        if (cost == null) {
          missing.push({
            side,
            cat,
            role,
            exp,
            reason: `Prototype lookup null (${protoCat} / ${protoRole} / ${protoExp})`,
          });
          rows.push({ side, cat, role, exp, cost: null, mapping: `${protoCat} -> ${protoRole}` });
        } else {
          rows.push({ side, cat, role, exp, cost, mapping: `${protoCat} -> ${protoRole}` });
        }
      }
    }
  }
}

if (rows.length !== 96) throw new Error(`expected 96 rows, got ${rows.length}`);

const sqlValues = rows
  .filter((r) => r.cost != null)
  .map((r) => {
    const esc = (s) => s.replace(/'/g, "''");
    return `(N'${r.side}', N'${esc(r.cat)}', N'${esc(r.role)}', N'${esc(r.exp)}', CAST(${r.cost} AS DECIMAL(19,6)))`;
  });

const mappingDoc = [
  'Analytics: Live roles match prototype Analytics roles.',
  'Data Engineering: Analyst→Engineer, Senior Analyst→Senior Engineer, Lead Analyst→Architect.',
  'BI: Analyst→BI Developer, Senior Analyst→BI Lead; Lead Analyst has no prototype role (MISSING).',
  'AIML: Analyst→ML Engineer, Senior Analyst→Data Scientist, Lead Analyst→Principal (category AI/ML in prototype).',
  'Experience: Live hyphen labels map to prototype en-dash (0-2 yrs → 0–2 yrs).',
  'Known prototype gap: Offshore AI/ML Principal 10+ yrs (affects Live AIML Lead Analyst 10+ yrs offshore).',
].join('\n');

const root = path.resolve(import.meta.dirname, '..');
const gridValues = rows.map((r) => {
  const esc = (s) => s.replace(/'/g, "''");
  const cost =
    r.cost == null ? 'NULL' : `CAST(${r.cost} AS DECIMAL(19,6))`;
  return `(N'${r.side}', N'${esc(r.cat)}', N'${esc(r.role)}', N'${esc(r.exp)}', ${cost}, N'${esc(r.mapping)}')`;
});

fs.writeFileSync(path.join(root, 'migrations/_seed_values_fragment.txt'), sqlValues.join(',\n'));
fs.writeFileSync(path.join(root, 'migrations/_master_grid_fragment.txt'), gridValues.join(',\n'));
fs.writeFileSync(
  path.join(root, 'migrations/_master_seed_meta.json'),
  JSON.stringify(
    {
      total_combinations: 96,
      insertable: sqlValues.length,
      missing,
      mapping_doc: mappingDoc,
    },
    null,
    2,
  ),
);
console.log(`96 combinations; ${sqlValues.length} insertable; ${missing.length} missing reference`);