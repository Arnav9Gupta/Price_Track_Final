"""Read-only retrieval of committed Additional Costs for one Working Draft."""
from sqlalchemy import text

APPROVED_COST_CODES = ('PT5B_1', 'PT5B_2', 'PT5B_3', 'PT5B_4')

class AdditionalCostRepository:
    def __init__(self, session):
        self.session = session

    def rows_for_draft(self, draft_id):
        # Return all four approved types, including staged-only records, so that
        # inconsistent partially-saved rows cannot be silently counted as zero.
        query = text('''
            SELECT c.draft_cost_id, t.cost_code, c.committed_total_cost,
                   c.saved_by, c.saved_at
            FROM pt.draft_additional_cost AS c
            JOIN pt.additional_cost_type AS t ON t.cost_type_id=c.cost_type_id
            WHERE c.draft_id=:draft_id AND t.cost_code IN
                  ('PT5B_1','PT5B_2','PT5B_3','PT5B_4')
            ORDER BY t.cost_code, c.draft_cost_id
        ''')
        return self.session.execute(query, {'draft_id': str(draft_id)}).mappings().all()
