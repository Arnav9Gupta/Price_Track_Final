from __future__ import annotations

"""Read-only Project Track opportunity repository."""

from fastapi import HTTPException
from sqlalchemy import text

from price_track.services.opportunity_identity import normalize_opportunity_id

_OPPORTUNITY_COLUMNS = """
                [Opportunity ID] AS opportunity_id,
                [Proposal Number] AS proposal_number,
                [Opportunity Name] AS name,
                [Stage Name] AS stage,
                [Opportunity Owner ID] AS owner_id,
                [Account Name] AS account_name,
                [Order Value] AS order_value,
                [Opportunity Type] AS opportunity_type,
                [Engagement Model] AS engagement_model,
                [Primary Capability] AS primary_capability,
                [Sub-Vertical SF] AS sub_vertical,
                [Region] AS region,
                [Close Date] AS close_date,
                [Opportunity Owner Name] AS owner_name,
                [Project Tenure] AS project_tenure
"""


class OpportunityReader:
    """Read-only repository for Project Track reference data."""

    def __init__(self, factory):
        self.__factory = factory

    def list(
        self,
        offset=0,
        limit=20,
        stage=None,
        owner=None,
        sort="opportunity_id",
    ):
        """List opportunities with filtering and pagination."""

        columns = {
            "opportunity_id": "[Opportunity ID]",
            "name": "[Opportunity Name]",
            "stage": "[Stage Name]",
        }

        if sort not in columns:
            raise HTTPException(
                status_code=422,
                detail="Invalid sort column",
            )

        clauses = ["[Opportunity ID] IS NOT NULL"]

        params = {
            "offset": offset,
            "limit": limit,
        }

        if stage is not None:
            clauses.append("[Stage Name] = :stage")
            params["stage"] = stage

        if owner is not None:
            clauses.append("[Opportunity Owner ID] = :owner")
            params["owner"] = owner

        query = f"""
            SELECT
                {_OPPORTUNITY_COLUMNS}
            FROM dbo.salesforce_opportunities
            WHERE
        """

        query += " AND ".join(clauses)

        # Prevent duplicate ORDER BY expressions.
        if sort == "opportunity_id":
            order_by = (
                "CONVERT(nvarchar(4000), [Opportunity ID])"
            )
        else:
            order_by = (
                f"CONVERT(nvarchar(4000), {columns[sort]}), "
                "CONVERT(nvarchar(4000), [Opportunity ID])"
            )

        query += (
            f" ORDER BY {order_by}"
            " OFFSET :offset ROWS"
            " FETCH NEXT :limit ROWS ONLY"
        )

        with self.__factory() as session:
            rows = session.execute(
                text(query),
                params,
            ).mappings().all()

        return [dict(row) for row in rows]

    def list_by_opportunity_ids(self, opportunity_ids: list[str]) -> list[dict]:
        """Load opportunities from Project Track by pricing-case opportunity_id values."""
        keys: list[str] = []
        seen: set[str] = set()
        for raw in opportunity_ids:
            normalized = normalize_opportunity_id(raw)
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            keys.append(normalized)
        if not keys:
            return []

        placeholders = ", ".join(f":id{i}" for i in range(len(keys)))
        params = {f"id{i}": value for i, value in enumerate(keys)}
        query = text(
            f"""
            SELECT
                {_OPPORTUNITY_COLUMNS}
            FROM dbo.salesforce_opportunities
            WHERE UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), [Opportunity ID]))), N''))
                  IN ({placeholders})
            ORDER BY CONVERT(nvarchar(4000), [Opportunity ID])
            """
        )

        with self.__factory() as session:
            rows = session.execute(query, params).mappings().all()

        return [dict(row) for row in rows]

    def get(self, identifier):
        """Retrieve one opportunity by its source ID."""

        query = text(
            f"""
            SELECT
                {_OPPORTUNITY_COLUMNS}
            FROM dbo.salesforce_opportunities
            WHERE UPPER(NULLIF(LTRIM(RTRIM(CONVERT(nvarchar(4000), [Opportunity ID]))), N''))
                  = UPPER(NULLIF(LTRIM(RTRIM(:identifier)), N''))
            """
        )

        with self.__factory() as session:
            rows = session.execute(
                query,
                {"identifier": identifier},
            ).mappings().all()

        if not rows:
            raise HTTPException(
                status_code=404,
                detail="Opportunity not found",
            )

        if len(rows) != 1:
            raise HTTPException(
                status_code=409,
                detail="Source opportunity identifier is ambiguous",
            )

        return dict(rows[0])

    def user_exists(self, user_id):
        """Check whether a Project Track user is active."""

        query = text(
            """
            SELECT id
            FROM dbo.auth_users
            WHERE id = :id
              AND status = :status
            """
        )

        with self.__factory() as session:
            row = session.execute(
                query,
                {
                    "id": str(user_id),
                    "status": "active",
                },
            ).first()

        return row is not None
