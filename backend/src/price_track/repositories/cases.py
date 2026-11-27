from sqlalchemy import text

class CaseRepository:
    def __init__(self, session): self.session=session
    def get(self, case_id):
        return self.session.execute(text('SELECT case_id,opportunity_id,proposal_number,case_status,created_by,created_at FROM pt.pricing_case WHERE case_id=:id'),{'id':str(case_id)}).mappings().first()
    def by_opportunity(self, identifier):
        return self.session.execute(text('SELECT case_id,opportunity_id,proposal_number,case_status,created_by,created_at FROM pt.pricing_case WHERE opportunity_id=:id'),{'id':identifier}).mappings().first()
    def list(self, offset, limit):
        return self.session.execute(text('SELECT case_id,opportunity_id,proposal_number,case_status,created_by,created_at FROM pt.pricing_case ORDER BY created_at,case_id OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY'),{'offset':offset,'limit':limit}).mappings().all()
    def insert_case(self, values):
        self.session.execute(text('INSERT INTO pt.pricing_case (case_id,opportunity_id,proposal_number,case_status,created_by,created_at) VALUES (:case_id,:opportunity_id,:proposal_number,:case_status,:created_by,:created_at)'),values)
    def insert_draft(self, values):
        self.session.execute(text('INSERT INTO pt.working_draft (draft_id,case_id,draft_status,currency_code,hours_per_month,bench_loading_pct,updated_at) VALUES (:draft_id,:case_id,:draft_status,:currency_code,:hours_per_month,:bench_loading_pct,:updated_at)'),values)
