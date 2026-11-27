
"""Read-only Project Track opportunity repository."""

from fastapi import HTTPException
from sqlalchemy import text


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

        query = """
            SELECT
                [Opportunity ID] AS opportunity_id,
                [Proposal Number] AS proposal_number,
                [Opportunity Name] AS name,
                [Stage Name] AS stage,
                [Opportunity Owner ID] AS owner_id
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

    def get(self, identifier):
        """Retrieve one opportunity by its source ID."""

        query = text(
            """
            SELECT
                [Opportunity ID] AS opportunity_id,
                [Proposal Number] AS proposal_number,
                [Opportunity Name] AS name,
                [Stage Name] AS stage,
                [Opportunity Owner ID] AS owner_id
            FROM dbo.salesforce_opportunities
            WHERE [Opportunity ID] = :identifier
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
