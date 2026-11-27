"""Explicit opt-in SQL tests; Project Track is database-level read-only (Updateability=READ_ONLY); both databases use the same Windows account."""
import os
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from price_track.config import Settings
from price_track.db.connections import create_connections, validate_database
 
pytestmark=pytest.mark.integration_sql
 
 
@pytest.fixture(scope='module')
def live():
    if os.environ.get('RUN_LOCAL_SQL_INTEGRATION') != '1':
        pytest.skip('NOT RUN: opt in only on an approved local SQL Server (set RUN_LOCAL_SQL_INTEGRATION=1)')
    settings=Settings()
    databases=create_connections(settings)
    try:yield databases
    finally:databases.dispose()
 
 
def test_schema_and_table_counts(live):
    assert validate_database(live.price_engine,'PriceTrack_Dev','pt',28)['tables']==28
    assert validate_database(live.project_engine,'sandbox_project-track','dbo',260)['tables']==260
 
 
def test_synthetic_reference_availability(live):
    with live.project_engine.connect() as con:
        assert con.scalar(text('SELECT COUNT_BIG(*) FROM dbo.salesforce_opportunities'))>0
        assert con.scalar(text('SELECT COUNT_BIG(*) FROM dbo.auth_users'))>0
        assert con.scalar(text('SELECT COUNT_BIG(*) FROM dbo.projects_unified'))>0
 
 
def test_project_database_is_read_only(live):
    with live.project_engine.connect() as con:
        assert con.scalar(text('SELECT DB_NAME()'))=='sandbox_project-track'
        assert con.scalar(text(
            "SELECT CAST(DATABASEPROPERTYEX(DB_NAME(), 'Updateability') AS varchar(20))"
        ))=='READ_ONLY'
 
 
def test_project_select_works_and_not_sysadmin(live):
    with live.project_engine.connect() as con:
        assert con.scalar(text('SELECT HAS_PERMS_BY_NAME(:obj, :kind, :permission)'),
                          {'obj':'dbo.salesforce_opportunities','kind':'OBJECT','permission':'SELECT'})==1
        assert con.scalar(text('SELECT IS_SRVROLEMEMBER(:role)'),{'role':'sysadmin'})==0
 
 
def test_project_write_is_rejected(live):
    with live.project_engine.connect() as con:
        # Guard: never attempt the probe on a writable database.
        assert con.scalar(text(
            "SELECT CAST(DATABASEPROPERTYEX(DB_NAME(), 'Updateability') AS varchar(20))"
        ))=='READ_ONLY','Database is writable; refusing to run write probe'
        with pytest.raises(DBAPIError) as exc:
            con.execute(text('CREATE TABLE dbo.__readonly_probe (id INT)'))
        assert '3906' in str(exc.value) or 'read-only' in str(exc.value).lower()
        con.rollback()
 
 
def test_price_principal_has_required_permissions(live):
    with live.price_engine.connect() as con:
        assert con.scalar(text('SELECT IS_SRVROLEMEMBER(:role)'),{'role':'sysadmin'})==0
        for permission in ('SELECT','INSERT','UPDATE','DELETE'):
            assert con.scalar(text('SELECT HAS_PERMS_BY_NAME(:obj, :kind, :permission)'),
                              {'obj':'pt.pricing_case','kind':'OBJECT','permission':permission})==1