def test_extra_resources_prototype_formula():
    contracted, actual = 160, 200
    extra_hours = max(0, actual - contracted)
    assert extra_hours == 40
    assert extra_hours / 40 == 1

    assert max(0, 120 - 160) / 40 == 0
    assert max(0, 180 - 160) / 40 == 0.5