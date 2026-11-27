"""Step 6E-D9A: read-only local verification; never writes to SQL Server."""
import os
from decimal import Decimal
from uuid import UUID
from sqlalchemy import text
from price_track.config import get_settings
from price_track.db.connections import create_connections
from price_track.services.financial import preview_inputs
from price_track.calculations.saved_additional_costs import aggregate_saved_costs

DRAFTS = (
    'D821BBEB-E0F6-5D40-8469-8AB4F6B730DB',
    'D8140E92-5BE5-58DB-996F-A8D1658BC506',
    '02A19C49-2C40-5631-BFC0-E131C61754AB',
)
COST_SQL = text('''SELECT t.cost_code,c.committed_total_cost,c.saved_by,c.saved_at
FROM pt.draft_additional_cost c
JOIN pt.additional_cost_type t ON t.cost_type_id=c.cost_type_id
WHERE c.draft_id=:id AND t.cost_code IN ('PT5B_1','PT5B_2','PT5B_3','PT5B_4')''')
RESOURCE_SQL = text('''SELECT draft_resource_id,delivery_side,people,months,billability_pct,
unused_capacity_covered,effective_cost_rate,effective_price_rate,rate_currency
FROM pt.draft_resource WHERE draft_id=:id''')
HOURS_SQL = text('SELECT hours_per_month,case_id FROM pt.working_draft WHERE draft_id=:id')

def main():
    if os.getenv('RUN_D9A_READONLY') != 'YES':
        raise SystemExit('Skipped: set RUN_D9A_READONLY=YES for explicitly approved read-only SQL verification.')
    cfg = get_settings()
    db = create_connections(cfg)
    try:
        with db.price_engine.connect() as conn:
            if conn.scalar(text('SELECT DB_NAME()')) != 'PriceTrack_Dev':
                raise RuntimeError('Refusing unexpected database')
            for draft in DRAFTS:
                info = conn.execute(HOURS_SQL, {'id': draft}).mappings().one_or_none()
                if info is None:
                    print(f'{draft}: NOT FOUND (not a pass)')
                    continue
                saved_rows = [dict(r) for r in conn.execute(COST_SQL, {'id': draft}).mappings().all()]
                total, count = aggregate_saved_costs(saved_rows)
                print(f'{draft}: saved_items={count} saved_total={total} expected_items=4 expected_total=1000.0000')
                assert count == 4 and total == Decimal('1000.0000'), 'Saved-cost baseline mismatch'
                rows = [dict(r) for r in conn.execute(RESOURCE_SQL, {'id': draft}).mappings().all()]
                # pyodbc maps SQL Server bit to bool; verify before calculation.
                for row in rows:
                    assert isinstance(row['unused_capacity_covered'], bool)
                preview = preview_inputs(UUID(str(info['case_id'])), info['hours_per_month'], rows,
                    saved_additional_cost=total, saved_cost_items=count)
                print('  status:', preview.status, 'resources:', len(rows))
                print('  provisional_regions:', preview.provisional_regions)
                print('  bench:', preview.provisional_bench_cost,
                      'overall_cost:', preview.provisional_total_cost,
                      'revenue:', preview.provisional_total_revenue,
                      'cm_fraction:', preview.provisional_overall_cm_pct)
                assert preview.status == 'blocked' and preview.total_cost is None
                if preview.provisional_total_cost is not None:
                    assert preview.saved_additional_cost == total
                    assert preview.saved_cost_items == count
                    regional = preview.provisional_regions
                    rc = sum((v['resource_cost'] for v in regional.values()), Decimal(0))
                    rev = sum((v['revenue'] for v in regional.values()), Decimal(0))
                    assert preview.provisional_bench_cost == rc * Decimal('0.05')
                    assert preview.provisional_total_cost == rc * Decimal('1.05') + total
                    assert preview.provisional_total_revenue == rev
                else:
                    print('  Provisional totals blocked; inspect blockers:', preview.blockers)
    finally:
        db.dispose()

if __name__ == '__main__':
    main()
