from database import flat


def test_lists_become_text():
    chunk = {"chunk_id": "nice_ng28_v2_0042", "version": 2, "mesh_terms": ["Metformin", "Insulin"], "populations": []}
    assert flat(chunk) == {"chunk_id": "nice_ng28_v2_0042", "version": 2,
                           "mesh_terms": "Metformin; Insulin", "populations": ""}