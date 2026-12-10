"""Insert-only provisional pricing versions. The service owns the transaction."""
import json
from datetime import datetime, timezone
from decimal import Decimal
from types import MappingProxyType
from uuid import UUID, uuid4

from sqlalchemy import text


def json_value(value):
    """Keep monetary decimals exact in the stored preview JSON."""
    if isinstance(value, (dict, MappingProxyType)):
        return {key: json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]
    if isinstance(value, Decimal):
        return format(value, 'f')
    if isinstance(value, (UUID, datetime)):
        return str(value)
    return value


class VersionRepository:
    def __init__(self, session):
        self.session = session

    def execute(self, sql, params):
        return self.session.execute(text(sql), params)

    def provisional_contract(self):
        """Fail closed against a partial or incompatible migration."""
        rows = self.execute('''
            SELECT t.name AS table_name, c.name AS column_name, c.is_nullable
            FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id
            JOIN sys.columns c ON c.object_id=t.object_id
            WHERE s.name=N'pt' AND t.name IN
              (N'pricing_version',N'version_resource',N'version_additional_cost',
               N'version_provisional_result',N'version_financial_result')
        ''', {}).mappings().all()
        columns = {(r['table_name'], r['column_name']): bool(r['is_nullable']) for r in rows}
        required = {
            'pricing_version': ('captured_at', 'captured_by', 'source_draft_id',
                                'captured_draft_revision', 'submitted_at', 'submitted_by',
                                'governance_version_id'),
            'version_resource': ('source_draft_resource_id',),
            'version_financial_result': ('onshore_cost', 'offshore_cost', 'bench_cost',
                                         'additional_cost', 'total_cost', 'total_revenue'),
            'version_provisional_result': ('version_id', 'financial_status',
                                           'blockers_json', 'preview_json',
                                           'calculation_revision', 'captured_at'),
        }
        if any((table, col) not in columns for table, names in required.items() for col in names):
            return False
        if not all(columns['pricing_version', col] for col in
                   ('submitted_at', 'submitted_by', 'governance_version_id')):
            return False
        if any(columns['version_financial_result', col] for col in
               required['version_financial_result']):
            return False
        names = set(self.execute('''
            SELECT name FROM sys.indexes WHERE object_id IN
              (OBJECT_ID(N'pt.pricing_version'),OBJECT_ID(N'pt.version_resource'))
            UNION ALL SELECT name FROM sys.check_constraints
            WHERE parent_object_id IN
              (OBJECT_ID(N'pt.pricing_version'),OBJECT_ID(N'pt.version_provisional_result'))
        ''', {}).scalars())
        triggers = set(self.execute('''SELECT name FROM sys.triggers
            WHERE parent_id IN (OBJECT_ID(N'pt.pricing_version'),
                OBJECT_ID(N'pt.approval_request'),OBJECT_ID(N'pt.version_resource'),
                OBJECT_ID(N'pt.version_additional_cost'),
                OBJECT_ID(N'pt.version_provisional_result'),
                OBJECT_ID(N'pt.version_financial_result'))''', {}).scalars())
        return ({'UX_version_source_revision', 'UX_version_resource_source',
                 'CK_version_provisional_state', 'CK_version_provisional_result_status',
                 'CK_version_provisional_result_blockers',
                 'CK_version_provisional_result_preview'} <= names
                and {'TR_approval_request_no_provisional', 'TR_version_status_guard',
                     'TR_version_immutable_inputs',
                     'TR_version_resource_immutable', 'TR_version_cost_immutable',
                     'TR_version_provisional_result_guard',
                     'TR_version_final_result_no_provisional'} <= triggers)

    def lock_case(self, case_id):
        self.execute('SELECT case_id FROM pt.pricing_case WITH (UPDLOCK,HOLDLOCK) '
                     'WHERE case_id=:case_id', {'case_id': str(case_id)}).one()

    def case(self, case_id):
        return self.execute('SELECT opportunity_id,proposal_number FROM pt.pricing_case '
                            'WHERE case_id=:case_id', {'case_id': str(case_id)}).mappings().first()

    def duplicate(self, draft_id, revision):
        return bool(self.execute('''SELECT TOP (1) 1 FROM pt.pricing_version WITH (UPDLOCK,HOLDLOCK)
            WHERE source_draft_id=:draft_id AND captured_draft_revision=:revision''',
            {'draft_id': str(draft_id), 'revision': revision}).scalar())

    def next_number(self, case_id):
        return self.execute('''SELECT COALESCE(MAX(version_number),0)+1
            FROM pt.pricing_version WITH (UPDLOCK,HOLDLOCK) WHERE case_id=:case_id''',
            {'case_id': str(case_id)}).scalar_one()

    def has_promoted_business_version(self, case_id) -> bool:
        """True when the case has a Submitted, Approved, or Returned pricing version."""
        return bool(
            self.execute(
                '''SELECT TOP (1) 1 FROM pt.pricing_version WITH (UPDLOCK,HOLDLOCK)
                   WHERE case_id=:case_id
                     AND version_status IN (N'Submitted', N'Approved', N'Returned')''',
                {'case_id': str(case_id)},
            ).scalar(),
        )

    def allocate_capture_version_number(self, case_id) -> int:
        """
        Allocate the next capture version_number.

        First business capture stays physical V1 when no promoted version exists and
        the version_number space is free. After a promoted row exists, use MAX+1.
        """
        if self.has_promoted_business_version(case_id):
            return int(self.next_number(case_id))
        occupied = int(
            self.execute(
                '''SELECT COALESCE(MAX(version_number), 0)
                   FROM pt.pricing_version WITH (UPDLOCK,HOLDLOCK)
                   WHERE case_id=:case_id''',
                {'case_id': str(case_id)},
            ).scalar_one(),
        )
        if occupied == 0:
            return 1
        return int(self.next_number(case_id))

    def insert_provisional(self, candidate, draft, case, number):
        version_id = str(uuid4())
        captured_at = candidate.captured_at.astimezone(timezone.utc).replace(tzinfo=None)
        header = dict(version_id=version_id, case_id=candidate.case_id,
                      version_number=number, version_status='Provisional',
                      captured_at=captured_at, captured_by=candidate.captured_by,
                      source_draft_id=candidate.source_draft_id,
                      captured_draft_revision=candidate.source_revision,
                      opportunity_id_snapshot=case['opportunity_id'],
                      source_proposal_number=case['proposal_number'],
                      vertical_snapshot=draft['vertical'],
                      **{key: candidate.assumptions[key] for key in
                         ('currency_code', 'hours_per_month', 'bench_loading_pct',
                          'discount_pct', 'calculation_revision')})
        cols = tuple(header)
        self.execute('INSERT INTO pt.pricing_version ('+','.join(cols)+
                     ') VALUES ('+','.join(':'+col for col in cols)+')', header)
        resource_columns = ('delivery_side', 'category_snapshot', 'role_ref', 'experience_snapshot',
            'location_type', 'people', 'months', 'billability_pct',
            'unused_capacity_covered', 'original_cost_rate', 'original_price_rate',
            'effective_cost_rate', 'effective_price_rate', 'rate_source_ref',
            'rate_currency', 'notes')
        for resource in candidate.resources:
            row = {key: resource[key] for key in resource_columns}
            row.update(version_resource_id=str(uuid4()), version_id=version_id,
                       source_draft_resource_id=str(resource['draft_resource_id']))
            cols = tuple(row)
            self.execute('INSERT INTO pt.version_resource ('+','.join(cols)+
                         ') VALUES ('+','.join(':'+col for col in cols)+')', row)
        cost_columns = ('cost_type_id', 'cost_item_name_snapshot',
            'fixed_notes_snapshot', 'quantity', 'unit_cost', 'months',
            'saved_by', 'saved_at')
        for cost in candidate.committed_costs:
            row = {key: cost[key] for key in cost_columns}
            row.update(version_cost_id=str(uuid4()), version_id=version_id,
                       total_cost=cost['committed_total_cost'])
            cols = tuple(row)
            self.execute('INSERT INTO pt.version_additional_cost ('+','.join(cols)+
                         ') VALUES ('+','.join(':'+col for col in cols)+')', row)
        result = dict(version_id=version_id, financial_status='Blocked',
                      blockers_json=json.dumps(json_value(candidate.blockers)),
                      preview_json=json.dumps(json_value(candidate.financial_preview)
                          if candidate.financial_preview is not None else
                          {'status': 'blocked', 'preview_available': False}),
                      calculation_revision=candidate.assumptions['calculation_revision'],
                      captured_at=captured_at)
        cols = tuple(result)
        self.execute('INSERT INTO pt.version_provisional_result ('+','.join(cols)+
                     ') VALUES ('+','.join(':'+col for col in cols)+')', result)
        return dict(version_id=version_id, case_id=candidate.case_id,
                    version_number=number, version_status='Provisional',
                    source_draft_id=candidate.source_draft_id,
                    captured_draft_revision=candidate.source_revision)
