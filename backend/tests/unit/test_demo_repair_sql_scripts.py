"""Contract checks for local_dev SSMS repair scripts (no database I/O)."""
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'migrations'

SALES_PREVIEW = (ROOT / 'local_dev_demo_sales_assignment_repair_preview.sql').read_text(encoding='utf-8')
SALES_APPLY = (ROOT / 'local_dev_demo_sales_assignment_repair_apply.sql').read_text(encoding='utf-8')
PT5A_PREVIEW = (ROOT / 'local_dev_pt5a_pending_approval_repair_preview.sql').read_text(encoding='utf-8')
PT5A_APPLY = (ROOT / 'local_dev_pt5a_pending_approval_repair_apply.sql').read_text(encoding='utf-8')
LEGACY_PREVIEW = (ROOT / 'local_dev_legacy_scenario_reclassify_preview.sql').read_text(encoding='utf-8')
LEGACY_APPLY = (ROOT / 'local_dev_legacy_scenario_reclassify_apply.sql').read_text(encoding='utf-8')
LEGACY_VERIFY = (ROOT / 'local_dev_legacy_scenario_reclassify_verify.sql').read_text(encoding='utf-8')
KIND_PREVIEW = (ROOT / 'local_dev_scenario_kind_check_preview.sql').read_text(encoding='utf-8')
KIND_APPLY = (ROOT / 'local_dev_scenario_kind_check_apply.sql').read_text(encoding='utf-8')
KIND_VERIFY = (ROOT / 'local_dev_scenario_kind_check_verify.sql').read_text(encoding='utf-8')
NEW_BASE_VERIFY = (ROOT / 'local_dev_new_base_scenario_completeness_verify.sql').read_text(encoding='utf-8')


def test_sales_scripts_do_not_reference_fictitious_audit_table():
    assert 'dbo.pt_assignment_audit' not in SALES_APPLY


def test_legacy_reclassify_scoped_to_three_pinned_scenario_ids():
    for blob in (LEGACY_PREVIEW, LEGACY_APPLY, LEGACY_VERIFY):
        assert '37D97962-98B4-55B2-BB59-A4B95CD48C01' in blob
        assert 'BE30FC5C-A529-52AE-A7CA-6E2BEFAEE405' in blob
        assert '550F74BD-00D1-5329-AD75-B9D782A06FFF' in blob
    assert '@ExpectedTargetCount int = 3' in LEGACY_PREVIEW
    assert '@ExpectedTargetCount int = 3' in LEGACY_APPLY
    assert 'UPDATE ps' in LEGACY_APPLY
    assert 'INNER JOIN @Targets' in LEGACY_APPLY.split('UPDATE ps', 1)[1]
    assert 'COUNT_BIG(res.scenario_resource_id)' in LEGACY_APPLY
    assert 'COUNT_BIG(sac.scenario_cost_id)' in LEGACY_APPLY
    assert '1859160.0000' in LEGACY_APPLY
    assert '3142056.0000' in LEGACY_APPLY
    assert '(ps.deleted_at IS NULL) <>' not in LEGACY_APPLY
    assert '@CaseScope' in LEGACY_APPLY
    assert '@ExpectedScenarioScopeCount int = 8' in LEGACY_APPLY
    assert '@PvBaseline' in LEGACY_APPLY
    assert '@VfrScopeBaseline' in LEGACY_APPLY
    assert 'ps.deleted_at IS NULL AND b.deleted_at IS NOT NULL' in LEGACY_APPLY


def test_legacy_apply_requires_operator_and_try_catch():
    assert '@RepairOperatorUserId uniqueidentifier = NULL' in LEGACY_APPLY
    assert '@ConfirmApply bit = 0' in LEGACY_APPLY
    assert '@Execute bit = 0' in LEGACY_APPLY
    assert 'SET XACT_ABORT ON' in LEGACY_APPLY
    assert 'BEGIN TRY' in LEGACY_APPLY
    assert 'IF @@TRANCOUNT > 0' in LEGACY_APPLY
    assert 'UPDLOCK, HOLDLOCK' in LEGACY_APPLY
    assert 'OperatorDataRepair' in LEGACY_APPLY
    assert 'THROW 59624' in LEGACY_APPLY


def test_legacy_apply_does_not_broad_update_incomplete_bases():
    apply_update = LEGACY_APPLY.split('UPDATE ps', 1)[1].split('IF @@ROWCOUNT', 1)[0]
    assert 'INNER JOIN @Targets' in apply_update
    assert 'snapshot_contract_version IS NULL' not in apply_update


def test_legacy_verify_is_read_only():
    assert 'UPDATE ' not in LEGACY_VERIFY.upper()
    assert 'INSERT INTO pt.pricing_scenario' not in LEGACY_VERIFY


def test_scenario_kind_check_migration_guarded():
    assert 'CK_scenario_kind' in KIND_PREVIEW
    compact = KIND_PREVIEW.replace(' ', '')
    assert "scenario_kind]=N''Saved''OR[scenario_kind]=N''Base''" in compact
    assert 'LegacyBase' in KIND_APPLY
    assert 'WITH CHECK ADD CONSTRAINT CK_scenario_kind' in KIND_APPLY
    assert '@Execute bit = 0' in KIND_APPLY
    assert 'UX_pricing_scenario_one_base_per_case' in KIND_APPLY
    assert 'UPDATE ' not in KIND_VERIFY.upper()


def test_scenario_kind_check_byte_capacity_not_character_division():
    for blob in (KIND_PREVIEW, KIND_APPLY):
        assert 'DATALENGTH(@LegacyBaseLiteral)' in blob or 'DATALENGTH(CAST(N' in blob
        assert 'DATALENGTH(N' not in blob.replace('DATALENGTH(@LegacyBaseLiteral)', '').replace(
            'DATALENGTH(CAST(N', '',
        )
    assert '@KindMaxLength <> -1 AND @KindMaxLength < @LegacyBaseBytes' in KIND_APPLY
    assert 'max_length_bytes' in KIND_PREVIEW
    assert 'DATALENGTH(N''LegacyBase'') / 2' not in KIND_PREVIEW
    assert 'DATALENGTH(N''LegacyBase'') / 2' not in KIND_APPLY


def test_scenario_kind_check_index_preservation():
    for blob in (KIND_PREVIEW, KIND_VERIFY):
        assert 'base_unique_index_key_columns' in blob
        assert 'base_unique_index_included_columns' in blob
    assert '@IndexIncludesPre' in KIND_APPLY
    assert '@IndexIncludesPost' in KIND_APPLY
    assert '@IndexKeysPre' in KIND_APPLY
    assert '@IndexKeysPost' in KIND_APPLY
    assert '@TxnCheckDefinition' in KIND_APPLY
    assert 'index filter_definition changed' in KIND_APPLY


def test_new_base_completeness_verify_is_read_only():
    assert 'snapshot_contract_version' in NEW_BASE_VERIFY
    assert 'INSERT INTO pt.pricing_scenario' not in NEW_BASE_VERIFY


def test_apply_scripts_require_repair_operator_not_sales_lead():
    assert '@RepairOperatorUserId uniqueidentifier = NULL' in SALES_APPLY
    assert '@RepairOperatorUserId uniqueidentifier = NULL' in PT5A_APPLY
    assert 'DECLARE @AuditActorUserId' not in SALES_APPLY
    assert 'DECLARE @AuditActorUserId' not in PT5A_APPLY


def test_pt5a_throw_59566_includes_state_and_route_snapshot_not_replaced():
    assert "THROW 59566, N'case_status not Draft and not aligned to @ProposedCaseStatus - resolve manually before apply.', 1" in PT5A_APPLY
    assert 'REPLACE(' not in PT5A_APPLY
    assert 'route_snapshot' in PT5A_PREVIEW


def test_pt5a_scripts_use_deployed_notification_columns():
    for blob in (PT5A_PREVIEW, PT5A_APPLY):
        assert 'notification_recipient_id' in blob
        assert 'notification_event_id' in blob
        assert 'recipient_user_id' in blob
        assert 'dedupe_key' in blob
        assert 'approval_request_id' not in blob.split('pt.notification_event')[1][:500]
        assert 'ne.channel' not in blob
        assert 'recipient_id' not in blob or 'notification_recipient_id' in blob


def test_pt5a_financial_preview_uses_total_projected_gm_pct():
    assert 'total_projected_gm_pct' in PT5A_PREVIEW
    assert 'actual_overall_gm_pct' not in PT5A_PREVIEW.split('version_financial_v2')[1].split('approval_request')[0]


def test_pt5a_wrong_notification_compares_recipient_record_id():
    assert 'A1114ABA-4A23-4677-BCC4-4088FF7BFDEE' in PT5A_PREVIEW
    assert '@WrongRecipientRecordId' in PT5A_APPLY
    assert 'EDBFD5D2-6BA4-4E23-B850-FA85A5707CDA' in PT5A_APPLY


def test_sales_assignment_requires_fifteen_stale_rows():
    assert '@ExpectedStaleCount int = 15' in SALES_PREVIEW
    assert '@ExpectedStaleCount int = 15' in SALES_APPLY


def test_pt5a_apply_financial_baseline_decimal_scales_match_deployed_schema():
    assert 'total_revenue decimal(19, 4)' in PT5A_APPLY
    assert 'total_cost decimal(19, 4)' in PT5A_APPLY
    assert 'cm_pct decimal(11, 6)' in PT5A_APPLY
    assert 'total_projected_gm_pct decimal(11, 6)' in PT5A_APPLY
    assert 'projected_onshore_gm_pct decimal(11, 6)' in PT5A_APPLY
    assert 'projected_offshore_gm_pct decimal(11, 6)' in PT5A_APPLY
    assert '@VfrCm decimal(19, 4)' not in PT5A_APPLY
    assert '@VfrGm decimal(19, 4)' not in PT5A_APPLY


def test_pt5a_apply_captures_full_vfr_row_inside_transaction():
    txn_block = PT5A_APPLY.split('BEGIN TRANSACTION', 1)[1]
    assert '@VfrBaseline TABLE' in txn_block
    assert 'WITH (UPDLOCK, HOLDLOCK)' in txn_block
    assert 'INNER JOIN @VfrBaseline AS b' in txn_block
    assert "THROW 59572, N'Post-update verification failed: V2 financial values changed.', 1" in PT5A_APPLY
    assert 'expected exactly one version_financial_result row for V2' in PT5A_APPLY


def _null_safe_equal(left, right):
    return left == right or (left is None and right is None)


def test_pt5a_v2_financial_snapshot_precision_regression():
    """PT5A V2 persisted CM/GM must survive exact post-repair verification (decimal(11,6))."""
    cm = Decimal('0.389722')
    gm = Decimal('0.318162')
    assert cm == cm.quantize(Decimal('0.000001'))
    assert gm == gm.quantize(Decimal('0.000001'))
    # decimal(19,4) scalar capture truncated CM/GM and falsely failed THROW 59572
    assert cm != cm.quantize(Decimal('0.0001'))
    assert gm != gm.quantize(Decimal('0.0001'))


def test_pt5a_financial_verification_unchanged_passes_modified_fails():
    baseline = {
        'total_revenue': Decimal('1859160.0000'),
        'total_cost': Decimal('1134604.6000'),
        'cm_pct': Decimal('0.389722'),
        'total_projected_gm_pct': Decimal('0.318162'),
    }

    def unchanged(after):
        return all(
            _null_safe_equal(baseline[k], after.get(k))
            for k in baseline
        )

    assert unchanged(dict(baseline))
    assert not unchanged({**baseline, 'cm_pct': Decimal('0.389723')})
    assert not unchanged({**baseline, 'total_projected_gm_pct': Decimal('0.318163')})
    assert not unchanged({**baseline, 'total_revenue': Decimal('1859160.0001')})