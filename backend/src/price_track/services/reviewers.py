"""Development-only reviewer preparation; does not authorize any approval API."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Mapping
from uuid import UUID


@dataclass(frozen=True)
class ReviewerStage:
    authority: str
    sequence: int
    completed: bool = False  # Supplied by a trusted approval service, never a client.


@dataclass(frozen=True)
class ReviewerResolution:
    authority: str
    sequence: int
    outcome: str
    candidate_role: str | None
    candidate_count: int
    reason: str
    reviewer_id: UUID | None = None


def _aware(value):
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class ReviewerResolver:
    """Identity discovery requires explicit scope and explicit permission contracts."""
    def __init__(self, directory, role_mapping: Mapping[str, str | None],
                 permission_mapping: Mapping[str, str] | None = None):
        self.directory = directory
        self.role_mapping = role_mapping
        self.permission_mapping = permission_mapping or {}

    def resolve_band(self, band, governance_repository, *, completed_sequences=(), **context):
        """Prepare configured sequential stages without activating governance.

        completed_sequences must originate from verified persisted decisions.
        """
        rows = list(governance_repository.approvers(band['band_id']))
        sequences = [r['sequence_number'] for r in rows]
        if (not rows or any(type(s) is not int or s < 1 for s in sequences)
                or len(set(sequences)) != len(sequences)
                or any(str(r['approval_mode']).casefold() != 'sequential' for r in rows)):
            return [ReviewerResolution(str(band['band_id']), 0, 'CONFIGURATION_INACTIVE',
                                       None, 0, 'Sequential stage configuration is unverified')]
        stages = [ReviewerStage(r['approver_role_key'], r['sequence_number'],
                                r['sequence_number'] in completed_sequences) for r in rows]
        return self.resolve(stages, **context)

    def resolve(self, stages, *, submitter_id, scope_type, scope_key,
                governance_active=False, now=None):
        now = _aware(now or datetime.now(timezone.utc))
        stages = list(stages)
        # No implicit order, tie resolution, or reviewer stage promotion.
        invalid = (not stages or any(type(s.sequence) is not int or s.sequence < 1 for s in stages)
                   or len({s.sequence for s in stages}) != len(stages))
        first_pending = min((s.sequence for s in stages if not s.completed), default=None)
        results = []
        for stage in sorted(stages, key=lambda s: s.sequence):
            role = self.role_mapping.get(stage.authority)
            def result(outcome, reason, count=0, reviewer=None):
                return ReviewerResolution(stage.authority, stage.sequence, outcome,
                                          role, count, reason, reviewer)
            if not governance_active or invalid or stage.completed or stage.sequence != first_pending:
                results.append(result('CONFIGURATION_INACTIVE', 'Governance or sequential stage is not active'))
                continue
            if not role:
                results.append(result('UNMAPPED_ROLE', 'No approved role mapping'))
                continue
            assignments = self.directory.assignments(role)
            active = [a for a in assignments if a['revoked_at'] is None
                      and (_aware(a['starts_at']) is None or _aware(a['starts_at']) <= now)
                      and (_aware(a['ends_at']) is None or now < _aware(a['ends_at']))]
            if not active:
                results.append(result('NO_ASSIGNMENT', 'No current assignment'))
                continue
            # Exact scope comparison. No inferred inheritance from organization to case.
            scoped = [a for a in active if scope_type is not None and scope_key is not None
                      and a['scope_type'] == scope_type
                      and a['scope_key_norm'] == scope_key
                      and (a['scope_key'] or '') == scope_key]
            if not scoped:
                results.append(result('SCOPE_MISMATCH', 'No assignment for the verified scope'))
                continue
            eligible = sorted({str(a['user_id']).lower() for a in scoped})
            non_submitters = [u for u in eligible if u != str(submitter_id).lower()]
            if not non_submitters:
                results.append(result('SELF_APPROVAL_BLOCKED', 'Submitter cannot review own submission', len(eligible)))
                continue
            permission = self.permission_mapping.get(stage.authority)
            if not permission or not self.directory.grants(role, permission):
                results.append(result('MISSING_PERMISSION', 'Explicit approval permission is not verified', len(non_submitters)))
                continue
            if len(non_submitters) != 1 or len(non_submitters) != len(eligible):
                results.append(result('AMBIGUOUS_ASSIGNMENT', 'Reviewer selection or separation of duties is unresolved', len(eligible)))
                continue
            results.append(result('RESOLVED', 'Eligible candidate for a future authorized approval service',
                                  1, UUID(non_submitters[0])))
        return results
