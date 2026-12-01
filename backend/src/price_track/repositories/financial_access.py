"""Financial cost visibility grants (dbo.user_roles financial_view + pricing:financial:view)."""
from uuid import UUID, uuid4

from sqlalchemy import text

from price_track.config import get_settings
from price_track.policies.local_dev_nine_personas import hr_demo_financial_view_allowed
from price_track.repositories.access_control import AccessControlRepository
from price_track.security.case_permissions import (
    FINANCIAL_VIEW_ROLE,
    PRICING_FINANCIAL_VIEW,
)


class FinancialAccessRepository:
    def __init__(self, session):
        self.session = session
        self.access = AccessControlRepository(session)

    def canonical_permission_key(self) -> str:
        row = self.session.execute(
            text(
                '''
            SELECT TOP (1) permission_key
            FROM dbo.access_permission
            WHERE permission_key = :canonical
               OR permission_key LIKE N'pricing:%financial%'
            ORDER BY CASE WHEN permission_key = :canonical THEN 0 ELSE 1 END
            '''
            ),
            {'canonical': PRICING_FINANCIAL_VIEW},
        ).scalar_one_or_none()
        return str(row) if row else PRICING_FINANCIAL_VIEW

    def user_can_view_costs(self, user_id: UUID, *, email: str | None = None) -> bool:
        """Honor explicit financial_view grants; HR only on nine-persona local dev."""
        settings = get_settings()
        if email and email.strip().lower().startswith('hr.'):
            if not hr_demo_financial_view_allowed(settings, email):
                return False
        key = self.canonical_permission_key()
        if self.access.user_has_permission(user_id, key):
            return True
        count = self.session.execute(
            text(
                '''
            SELECT COUNT_BIG(*) FROM dbo.user_roles
            WHERE user_id = :uid AND is_active = 1 AND role = :role
            '''
            ),
            {'uid': str(user_id), 'role': FINANCIAL_VIEW_ROLE},
        ).scalar_one()
        return int(count) > 0

    def dev_users_financial_state(self) -> list[dict]:
        users = self.session.execute(
            text(
                '''
            SELECT id, display_name, email FROM dbo.auth_users
            WHERE LOWER(email) LIKE N'%@example.com' AND status = N'active'
            ORDER BY display_name
            '''
            ),
        ).mappings()
        out = []
        for row in users:
            uid = row['id']
            email = str(row.get('email') or '')
            granted = self.user_can_view_costs(uid, email=email)
            if granted:
                perm = 'granted'
            elif email.lower().startswith('hr.'):
                perm = 'hr_default_denied'
            else:
                perm = 'not_granted'
            out.append(
                {
                    'user_id': str(uid),
                    'name': row.get('display_name') or email,
                    'email': email,
                    'financial_permission': perm,
                }
            )
        return out

    def set_financial_view(self, target_user_id: UUID, granted: bool, actor_id: UUID) -> bool:
        """Return previous granted state."""
        row = self.session.execute(
            text('SELECT email FROM dbo.auth_users WHERE id = :id'),
            {'id': str(target_user_id)},
        ).mappings().first()
        if not row:
            raise ValueError('Unknown user')
        email = str(row['email'] or '')
        settings = get_settings()
        if granted and email.lower().startswith('hr.'):
            if not hr_demo_financial_view_allowed(settings, email):
                raise ValueError('HR identities cannot receive financial permission')
        previous = self.user_can_view_costs(target_user_id, email=email)
        if granted:
            exists = self.session.execute(
                text(
                    '''
                SELECT COUNT_BIG(*) FROM dbo.user_roles
                WHERE user_id = :uid AND role = :role
                '''
                ),
                {'uid': str(target_user_id), 'role': FINANCIAL_VIEW_ROLE},
            ).scalar_one()
            if int(exists) == 0:
                self.session.execute(
                    text(
                        '''
                    INSERT INTO dbo.user_roles (user_id, role, is_active, created_at)
                    VALUES (:uid, :role, 1, SYSUTCDATETIME())
                    '''
                    ),
                    {'uid': str(target_user_id), 'role': FINANCIAL_VIEW_ROLE},
                )
        else:
            self.session.execute(
                text(
                    '''
                DELETE FROM dbo.user_roles
                WHERE user_id = :uid AND role = :role
                '''
                ),
                {'uid': str(target_user_id), 'role': FINANCIAL_VIEW_ROLE},
            )
        self._audit_access(
            actor_id=actor_id,
            target_user_id=target_user_id,
            action='grant' if granted else 'revoke',
            previous=previous,
            current=granted,
        )
        return previous

    def _audit_access(self, *, actor_id, target_user_id, action: str, previous: bool, current: bool) -> None:
        if self.session.connection().dialect.name == 'mssql':
            if self.session.scalar(text("SELECT OBJECT_ID(N'dbo.access_audit', N'U')")) is not None:
                details = (
                    f'{{"permission":"{PRICING_FINANCIAL_VIEW}","previous":{str(previous).lower()},'
                    f'"current":{str(current).lower()}}}'
                )
                self.session.execute(
                    text(
                        '''
                    INSERT INTO dbo.access_audit (
                        at, actor_id, action, target_user_id, role_key, scope_type, details
                    )
                    VALUES (SYSUTCDATETIME(), :actor, :action, :target, :role, N'org', :details)
                    '''
                    ),
                    {
                        'actor': str(actor_id),
                        'action': action,
                        'target': str(target_user_id),
                        'role': FINANCIAL_VIEW_ROLE,
                        'details': details,
                    },
                )
                return
        self.session.execute(
            text(
                '''
            INSERT INTO pt.case_event (
                event_id, case_id, actor_user_id, event_type, details_json, occurred_at
            )
            SELECT TOP (1)
                :eid,
                pc.case_id,
                :actor,
                N'AdminFinancialPermission',
                :details,
                SYSUTCDATETIME()
            FROM pt.pricing_case AS pc
            ORDER BY pc.created_at
            '''
            ),
            {
                'eid': str(uuid4()),
                'actor': str(actor_id),
                'details': (
                    f'{{"target_user_id":"{target_user_id}","previous":{str(previous).lower()},'
                    f'"current":{str(current).lower()}}}'
                ),
            },
        )