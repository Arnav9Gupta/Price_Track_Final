"""Step 6G approval read model and fail-closed write prerequisites."""
from fastapi import HTTPException
from sqlalchemy import text
from price_track.db.transactions import price_transaction
from price_track.repositories.governance import GovernanceRepository
from price_track.repositories.scenarios import ScenarioRepository
from price_track.services.resources import ResourceService
from price_track.services.scenarios import current_revision


class ApprovalService:
    def __init__(self, session, principal):
        self.session, self.principal = session, principal
        self.scope = ResourceService(session, principal)
        self.scenarios = ScenarioRepository(session)
        self.governance = GovernanceRepository(session)

    def _scope(self, case_id):
        return self.scope.scope(case_id)

    def _readiness(self, case_id):
        draft_id = self._scope(case_id)
        state = self.scenarios.current_state(draft_id)
        revision = current_revision(state)
        draft = state['draft']
        blockers = []
        if not draft.get('saved_at') or draft.get('saved_revision') != revision:
            blockers.append('Working Draft requires an explicit current Save Draft')
        version = self.session.execute(text('''SELECT TOP (1) version_id,version_number,
            version_status,captured_draft_revision FROM pt.pricing_version
            WHERE case_id=:case_id AND source_draft_id=:draft_id
            ORDER BY version_number DESC'''),
            {'case_id':str(case_id),'draft_id':str(draft_id)}).mappings().first()
        if not version or version['captured_draft_revision'] != revision:
            blockers.append('Current saved revision has no immutable pricing version')
        elif version['version_status'] == 'Provisional':
            blockers.append('Pricing version is provisional and cannot be submitted')
        elif version['version_status'] not in ('Submitted','Approved'):
            blockers.append('Pricing version status is unsupported')
        result = None
        if version:
            result = self.session.execute(text('''SELECT total_revenue,total_cost,
                total_projected_gm_pct,projected_onshore_gm_pct,projected_offshore_gm_pct
                FROM pt.version_financial_result WHERE version_id=:version_id'''),
                {'version_id':str(version['version_id'])}).mappings().first()
        if result is None or result['total_projected_gm_pct'] is None:
            blockers.append('Verified achieved GM and complete final financial result are unavailable')
        # The deployed governance table has no approved/active flag. Effective
        # dates alone cannot establish that a version was approved for routing.
        versions = self.governance.effective_versions()
        if len(versions) != 1:
            blockers.append('Exactly one approved effective governance version is required')
        else:
            blockers.append('Governance approval status is not represented in the deployed contract')
        blockers.append('All sequential reviewer identities and explicit decision permissions require verification')
        return {'case_id':str(case_id),'draft_id':str(draft_id),
                'current_revision':revision,'version_id':str(version['version_id']) if version else None,
                'ready':False,'blockers':blockers}

    def readiness(self, case_id):
        with price_transaction(self.session):
            return self._readiness(case_id)

    def history(self, case_id):
        with price_transaction(self.session):
            self._scope(case_id)
            return [dict(row) for row in self.session.execute(text('''
                SELECT r.approval_request_id,r.version_id,r.governance_version_id,
                       r.status,r.submitted_at,r.requested_by,r.route_snapshot
                FROM pt.approval_request r JOIN pt.pricing_version v ON v.version_id=r.version_id
                WHERE v.case_id=:case_id ORDER BY r.submitted_at,r.approval_request_id'''),
                {'case_id':str(case_id)}).mappings()]

    def detail(self, case_id, request_id):
        with price_transaction(self.session):
            self._scope(case_id)
            row = self.session.execute(text('''SELECT r.* FROM pt.approval_request r
                JOIN pt.pricing_version v ON v.version_id=r.version_id
                WHERE v.case_id=:case_id AND r.approval_request_id=:request_id'''),
                {'case_id':str(case_id),'request_id':str(request_id)}).mappings().first()
            if row is None:
                raise HTTPException(404, 'Approval request not found in Pricing Case')
            steps = [dict(s) for s in self.session.execute(text('''
                SELECT step_id,reviewer_role_key,reviewer_user_id,sequence_number,status
                FROM pt.approval_step WHERE approval_request_id=:request_id
                ORDER BY sequence_number,step_id'''),{'request_id':str(request_id)}).mappings()]
            decisions = [dict(d) for d in self.session.execute(text('''
                SELECT d.decision_id,d.step_id,d.actor_user_id,d.decision,d.comments,d.decided_at
                FROM pt.approval_decision d JOIN pt.approval_step s ON s.step_id=d.step_id
                WHERE s.approval_request_id=:request_id ORDER BY d.decided_at,d.decision_id'''),
                {'request_id':str(request_id)}).mappings()]
            return {'request':dict(row),'steps':steps,'decisions':decisions}

    def pending(self, case_id):
        with price_transaction(self.session):
            self._scope(case_id)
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
                {'case_id':str(case_id),'actor':str(self.principal.user_id)}).mappings()]

    def blocked_action(self, case_id, action):
        readiness = self.readiness(case_id)
        raise HTTPException(409, {'action':action,'blockers':readiness['blockers']})
