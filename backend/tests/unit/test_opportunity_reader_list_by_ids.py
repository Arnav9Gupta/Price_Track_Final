from price_track.repositories.opportunities import OpportunityReader


class _Session:
    def __init__(self, rows):
        self.rows = rows
        self.last_params = None

    def execute(self, query, params):
        self.last_params = params

        class _Result:
            def __init__(self, data):
                self.data = data

            def mappings(self):
                return self

            def all(self):
                return self.data

        return _Result(self.rows)


class _Factory:
    def __init__(self, session):
        self.session = session

    def __call__(self):
        return self

    def __enter__(self):
        return self.session

    def __exit__(self, *args):
        return False


def test_list_by_opportunity_ids_dedupes_and_uppercases():
    session = _Session([{'opportunity_id': '006PT5A000000000011', 'name': 'A', 'proposal_number': 'P'}])
    reader = OpportunityReader(_Factory(session))
    rows = reader.list_by_opportunity_ids([' 006pt5a000000000011 ', '006pt5a000000000011'])
    assert len(rows) == 1
    assert session.last_params == {'id0': '006PT5A000000000011'}