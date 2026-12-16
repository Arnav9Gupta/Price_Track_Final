"""Approval persistence contracts. Read paths use the deployed schema; writes stay blocked."""
from __future__ import annotations

from typing import Protocol, runtime_checkable
from uuid import UUID

from sqlalchemy import text


@runtime_checkable
class ApprovalWriteRepository(Protocol):
    """Verified transaction surface for Step 6G writes (not enabled offline)."""

    def create_submission(self, *, version_id: UUID, governance_version_id: UUID, actor_id: UUID,
                          route_snapshot: str) -> UUID: ...

    def record_decision(self, *, request_id: UUID, step_id: UUID, actor_id: UUID,
                        decision: str, comments: str | None) -> UUID: ...


class UnverifiedApprovalWriteRepository:
    """Fail-closed placeholder until SQL transaction contracts are approved."""

    REASON = 'Persisted approval submission transaction is unverified'

    def create_submission(self, **kwargs):
        raise NotImplementedError(self.REASON)

    def record_decision(self, **kwargs):
        raise NotImplementedError(self.REASON)


class ApprovalReadRepository:
    def __init__(self, session):
        self.session = session

    def history(self, case_id: UUID):
        return [dict(row) for row in self.session.execute(text('''
            SELECT r.approval_request_id,r.version_id,r.governance_version_id,
                   r.status,r.submitted_at,r.requested_by,r.route_snapshot
            FROM pt.approval_request r JOIN pt.pricing_version v ON v.version_id=r.version_id
            WHERE v.case_id=:case_id ORDER BY r.submitted_at,r.approval_request_id'''),
            {'case_id': str(case_id)}).mappings()]

    def request_detail(self, case_id: UUID, request_id: UUID):
        row = self.session.execute(text('''SELECT r.* FROM pt.approval_request r
            JOIN pt.pricing_version v ON v.version_id=r.version_id
            WHERE v.case_id=:case_id AND r.approval_request_id=:request_id'''),
            {'case_id': str(case_id), 'request_id': str(request_id)}).mappings().first()
        if row is None:
            return None
        steps = [
            dict(s)
            for s in self.session.execute(
                text(
                    '''SELECT s.step_id, s.reviewer_role_key, s.reviewer_user_id, s.sequence_number, s.status,
                              COALESCE(NULLIF(LTRIM(RTRIM(u.display_name)), N''), u.email) AS reviewer_display_name
                       FROM pt.approval_step AS s
                       LEFT JOIN dbo.auth_users AS u ON u.id = s.reviewer_user_id
                       WHERE s.approval_request_id=:request_id
                       ORDER BY s.sequence_number, s.step_id''',
                ),
                {'request_id': str(request_id)},
            ).mappings()
        ]
        decisions = [
            dict(d)
            for d in self.session.execute(
                text(
                    '''SELECT d.decision_id, d.step_id, d.actor_user_id, d.decision, d.comments, d.decided_at,
                              COALESCE(NULLIF(LTRIM(RTRIM(a.display_name)), N''), a.email) AS actor_display_name
                       FROM pt.approval_decision AS d
                       JOIN pt.approval_step AS s ON s.step_id = d.step_id
                       LEFT JOIN dbo.auth_users AS a ON a.id = d.actor_user_id
                       WHERE s.approval_request_id=:request_id
                       ORDER BY d.decided_at, d.decision_id''',
                ),
                {'request_id': str(request_id)},
            ).mappings()
        ]
        payload = {'request': dict(row), 'steps': steps, 'decisions': decisions}
        payload['actionable'] = str(row.get('status', '')) == 'Pending'
        return payload

    def pending_for_actor(self, case_id: UUID, actor_id: UUID):
        return [dict(row) for row in self.session.execute(text('''
            SELECT s.step_id,s.approval_request_id,s.reviewer_role_key,
                   s.sequence_number,s.status
            FROM pt.approval_step s
            JOIN pt.approval_request r ON r.approval_request_id=s.approval_request_id
            JOIN pt.pricing_version v ON v.version_id=r.version_id
            WHERE v.case_id=:case_id AND s.reviewer_user_id=:actor
              AND r.status=N'Pending' AND s.status=N'Pending'
              AND NOT EXISTS (SELECT 1 FROM pt.approval_step earlier
                WHERE earlier.approval_request_id=s.approval_request_id
                  AND earlier.sequence_number<s.sequence_number
                  AND earlier.status<>N'Approved')
            ORDER BY s.sequence_number,s.step_id'''),
            {'case_id': str(case_id), 'actor': str(actor_id)}).mappings()]

    def request_id_for_version_number(self, case_id: UUID, version_number: int) -> UUID | None:
        row = self.session.execute(
            text(
                '''
                SELECT TOP (1) r.approval_request_id
                FROM pt.approval_request AS r
                INNER JOIN pt.pricing_version AS v ON v.version_id = r.version_id
                WHERE v.case_id = :case_id AND v.version_number = :vn
                ORDER BY r.submitted_at DESC, r.approval_request_id DESC
                ''',
            ),
            {'case_id': str(case_id), 'vn': int(version_number)},
        ).mappings().first()
        if row is None:
            return None
        raw = row.get('approval_request_id')
        return UUID(str(raw)) if raw is not None else None

    def latest_request_status(self, case_id: UUID) -> str | None:
        row = self.session.execute(
            text(
                '''SELECT TOP (1) r.status FROM pt.approval_request r
                   JOIN pt.pricing_version v ON v.version_id=r.version_id
                   WHERE v.case_id=:case_id
                   ORDER BY r.submitted_at DESC,r.approval_request_id DESC''',
            ),
            {'case_id': str(case_id)},
        ).scalar()
        return str(row) if row is not None else None

    def latest_version_for_draft(self, case_id: UUID, draft_id: UUID):
        return self.session.execute(text('''SELECT TOP (1) version_id,version_number,
            version_status,captured_draft_revision FROM pt.pricing_version
            WHERE case_id=:case_id AND source_draft_id=:draft_id
            ORDER BY version_number DESC'''),
            {'case_id': str(case_id), 'draft_id': str(draft_id)}).mappings().first()

    def financial_result(self, version_id: UUID):
        return self.session.execute(text('''SELECT total_revenue,total_cost,
            total_projected_gm_pct,projected_onshore_gm_pct,projected_offshore_gm_pct
            FROM pt.version_financial_result WHERE version_id=:version_id'''),
            {'version_id': str(version_id)}).mappings().first()

    def version_financial_snapshot(self, version_id: UUID) -> dict | None:
        """Immutable submitted-version financial row for approval review surfaces."""
        row = self.session.execute(
            text(
                '''
                SELECT total_revenue, total_cost, cm_pct, total_projected_gm_pct,
                       actual_onshore_gm_pct, actual_offshore_gm_pct, actual_overall_gm_pct,
                       calculated_at
                FROM pt.version_financial_result
                WHERE version_id = :version_id
                ''',
            ),
            {'version_id': str(version_id)},
        ).mappings().first()
        if row is None:
            return None
        out: dict = {}
        for key, value in dict(row).items():
            out[key] = str(value) if value is not None and key != 'calculated_at' else value
        out['source'] = 'version_financial_result'
        return out

    def submitter_display(self, user_id: UUID | None) -> dict | None:
        if user_id is None:
            return None
        row = self.session.execute(
            text(
                '''
                SELECT id, email,
                       COALESCE(NULLIF(LTRIM(RTRIM(display_name)), N''), email) AS display_name
                FROM dbo.auth_users
                WHERE id = :id
                ''',
            ),
            {'id': str(user_id)},
        ).mappings().first()
        if row is None:
            return None
        return {
            'user_id': str(row['id']),
            'email': row.get('email'),
            'display_name': row.get('display_name'),
        }