"""Canonical UUID coercion for cross-layer comparisons (SQL Server vs Pydantic)."""
from uuid import UUID


def coerce_uuid(value: UUID | str) -> UUID:
    """Parse any supported UUID representation; invalid values raise ValueError."""
    if isinstance(value, UUID):
        return value
    return UUID(str(value))


def uuid_key(value: UUID | str) -> str:
    """Stable lowercase string for dict keys and SQL bind parameters."""
    return str(coerce_uuid(value)).lower()