from uuid import UUID
from types import SimpleNamespace

from price_track.repositories.case_dashboard import CaseDashboardRepository


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self.rows


class _Session:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, query, params):
        return _Result(self.rows)


def test_list_assignment_names_maps_client_partner_and_bu_head():
    case_id = UUID('fe1b7ef1-d27e-5274-bb85-1c28481e6239')
    rows = [
        {
            'case_id': case_id,
            'assignment_role': 'Client Partner',
            'display_name': 'Priya Menon',
        },
        {
            'case_id': case_id,
            'assignment_role': 'BU Head',
            'display_name': 'Neha Kapoor',
        },
        {
            'case_id': case_id,
            'assignment_role': 'Tech COE',
            'display_name': 'Aarav Rao',
        },
    ]
    repo = CaseDashboardRepository(_Session(rows))
    result = repo.list_assignment_names([case_id])
    key = str(case_id).lower()
    assert result[key]['client_partner'] == 'Priya Menon'
    assert result[key]['bu_head'] == 'Neha Kapoor'
    assert result[key]['tech_coe_estimator'] == 'Aarav Rao'