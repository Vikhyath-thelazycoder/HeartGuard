from heartguard.ecg.model import MESSAGES


def test_screening_only() -> None:
    assert MESSAGES["A"] == MESSAGES["O"]
    assert "record again" in MESSAGES["~"]
    for label in ("A", "O", "N"):
        text = MESSAGES[label].lower()
        assert "not a diagnosis" in text and "doctor" in text
        assert all(term not in text for term in ("112", "emergency", "heart attack", "you have"))
