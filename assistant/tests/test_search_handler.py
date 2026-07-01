from bot.handlers.search import _detect_intent, _encode_state, _decode_state


def test_encode_decode_state_roundtrip():
    encoded = _encode_state("food", {"type_": "North Indian", "city": "Jaipur"})
    db, filters = _decode_state(encoded)
    assert db == "food"
    assert filters["type_"] == "North Indian"
    assert filters["city"] == "Jaipur"


def test_encode_state_fits_telegram_limit():
    encoded = _encode_state("food", {"type_": "North Indian", "city": "Jaipur"})
    assert len(encoded.encode()) <= 64


def test_decode_state_no_filters():
    db, filters = _decode_state("srch:food")
    assert db == "food"
    assert filters == {}
