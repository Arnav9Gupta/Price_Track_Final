from sqlalchemy import text

COLUMNS = ('draft_resource_id','draft_id','delivery_side','category_snapshot','role_ref','experience_snapshot',
           'location_type','people','months','billability_pct','unused_capacity_covered',
           'original_cost_rate','original_price_rate','effective_cost_rate','effective_price_rate',
           'rate_source_ref','rate_currency','notes')

INSERT_REQUIRED_NONEMPTY = frozenset(
    {
        'draft_resource_id',
        'draft_id',
        'delivery_side',
        'role_ref',
        'people',
        'months',
        'billability_pct',
        'unused_capacity_covered',
    }
)


def bind_params_for_insert(row: dict) -> dict:
    """Every INSERT bind name in COLUMNS must be present; required business fields must be non-null."""
    missing_keys = [c for c in COLUMNS if c not in row]
    if missing_keys:
        raise ValueError('Missing INSERT bind parameters: ' + ', '.join(missing_keys))
    missing_required = [c for c in INSERT_REQUIRED_NONEMPTY if row.get(c) is None]
    if missing_required:
        raise ValueError('Missing required INSERT values: ' + ', '.join(missing_required))
    return {c: row.get(c) for c in COLUMNS}

class ResourceRepository:
    def __init__(self,session): self.session=session
    def draft(self,case_id,write=False):
        lock=' WITH (UPDLOCK,HOLDLOCK)' if write else ''
        return self.session.execute(text(
            'SELECT d.draft_id,d.draft_status,d.currency_code,c.created_by FROM pt.working_draft d'+lock+
            ' JOIN pt.pricing_case c ON c.case_id=d.case_id WHERE d.case_id=:case_id'),
            {'case_id':str(case_id)},
        ).mappings().first()
    def list(self,draft_id,side=None):
        sql='SELECT '+','.join(COLUMNS)+' FROM pt.draft_resource WHERE draft_id=:draft_id'
        params={'draft_id':str(draft_id)}
        if side:
            sql += ' AND LOWER(LTRIM(RTRIM(delivery_side)))=LOWER(LTRIM(RTRIM(:side)))'
            params['side'] = side
        return self.session.execute(text(sql+' ORDER BY draft_resource_id'),params).mappings().all()
    def get(self,draft_id,resource_id):
        return self.session.execute(text('SELECT '+','.join(COLUMNS)+' FROM pt.draft_resource WHERE draft_id=:draft_id AND draft_resource_id=:resource_id'),
            {'draft_id':str(draft_id),'resource_id':str(resource_id)}).mappings().first()
    def insert(self,row):
        params = bind_params_for_insert(row)
        self.session.execute(text('INSERT INTO pt.draft_resource ('+','.join(COLUMNS)+') VALUES ('+','.join(':'+c for c in COLUMNS)+')'),params)
    def update(self,draft_id,resource_id,changes):
        if not changes:return
        assert set(changes) <= set(COLUMNS) - {'draft_resource_id', 'draft_id', 'original_cost_rate', 'original_price_rate'}
        self.session.execute(text('UPDATE pt.draft_resource SET '+','.join(c+'=:'+c for c in changes)+
          ' WHERE draft_id=:draft_id AND draft_resource_id=:resource_id'),dict(changes,draft_id=str(draft_id),resource_id=str(resource_id)))
    def delete(self,draft_id,resource_id):
        self.session.execute(text('DELETE FROM pt.draft_resource WHERE draft_id=:draft_id AND draft_resource_id=:resource_id'),{'draft_id':str(draft_id),'resource_id':str(resource_id)})
    def touch(self,draft_id):
        self.session.execute(text('UPDATE pt.working_draft SET updated_at=SYSUTCDATETIME() WHERE draft_id=:id'),{'id':str(draft_id)})
