from metadata_check import mesh_boost, mesh_filter

CHUNKS = [{"mesh_terms": ["Hypertension"]},
          {"mesh_terms": ["Metformin", "Diabetes Mellitus, Type 2"]},
          {"mesh_terms": []}]
BY_MEANING = [0, 2, 1]


def test_filter_keeps_only_chunks_with_the_question_terms():
    assert mesh_filter(BY_MEANING, CHUNKS, {"Metformin"}) == [1]


def test_question_without_terms_is_not_filtered():
    assert mesh_filter(BY_MEANING, CHUNKS, set()) == BY_MEANING
    assert mesh_boost(BY_MEANING, CHUNKS, set()) == BY_MEANING


def test_boost_moves_matching_chunk_up_but_drops_nothing():
    # chunk 1 was 3rd by meaning, the shared term lifts it to 2nd
    assert mesh_boost(BY_MEANING, CHUNKS, {"Metformin"}) == [0, 1, 2]