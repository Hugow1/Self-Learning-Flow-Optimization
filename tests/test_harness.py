def test_render_json_roundtrip(render):
    assert render("{{ {'a': 1} | to_json }}") == '{"a":1}'
