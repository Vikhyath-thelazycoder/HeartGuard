from __future__ import annotations

import json
from pathlib import Path

import pytest

from heartguard.errors import ContractError
from heartguard.iot import contract
from heartguard.iot.contract import (
    BUFFER_END,
    ControlFrame,
    EcgFrame,
    EventFrame,
    VitalsFlag,
    VitalsFrame,
    decode_buffer,
)

pytestmark = pytest.mark.unit

VECTORS = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "iot" / "contract_vectors.json").read_text("utf-8")
)
TYPES = {cls.__name__: cls for cls in (VitalsFrame, EventFrame, EcgFrame, ControlFrame)}


@pytest.mark.parametrize("name", sorted(VECTORS["vectors"]))
def test_shared_vectors_encode_and_decode(name: str) -> None:
    vector = VECTORS["vectors"][name]
    cls = TYPES[vector["type"]]
    frame = cls.model_validate(vector["fields"])
    assert frame.encode().hex() == vector["hex"]
    assert cls.decode(bytes.fromhex(vector["hex"])) == frame


def test_vector_file_matches_contract_constants() -> None:
    assert VECTORS["service_uuid"] == contract.SERVICE_UUID
    assert VECTORS["characteristics"] == contract.CHARACTERISTIC_UUIDS
    assert VECTORS["required_mtu"] == contract.REQUIRED_MTU


def test_frame_sizes_match_docs_28() -> None:
    assert (VitalsFrame.LAYOUT.size, EventFrame.LAYOUT.size) == (16, 11)
    assert (EcgFrame.LAYOUT.size, ControlFrame.LAYOUT.size) == (44, 5)
    assert EcgFrame.LAYOUT.size + 3 <= contract.REQUIRED_MTU  # 3-byte ATT header


def test_wrong_length_is_rejected() -> None:
    with pytest.raises(ContractError, match="expected 16 bytes"):
        VitalsFrame.decode(b"\x00" * 15)


def test_invalid_contact_and_reserved_flag_bits_are_rejected() -> None:
    good = bytearray.fromhex(VECTORS["vectors"]["vitals_rest"]["hex"])
    bad_contact = bytes(good[:11] + b"\x02" + good[12:])  # contact is byte 11
    bad_flags = bytes(good[:15] + b"\x08")
    for data in (bad_contact, bad_flags):
        with pytest.raises(ContractError):
            VitalsFrame.decode(data)


def test_out_of_range_value_is_rejected() -> None:
    data = bytearray.fromhex(VECTORS["vectors"]["vitals_rest"]["hex"])
    data[9] = 101  # spo2 > 100
    with pytest.raises(ContractError, match="out of range"):
        VitalsFrame.decode(bytes(data))


def test_seq_reserved_for_buffer_end_cannot_be_a_reading() -> None:
    with pytest.raises(ContractError):
        VitalsFrame.decode(BUFFER_END)


def test_buffer_replay_round_trip() -> None:
    frames = [
        VitalsFrame(
            seq=i,
            device_time_ms=i * 1000,
            hr_bpm=70,
            spo2_pct=97,
            signal_quality=80,
            contact=True,
            motion_g_x100=100,
            battery_pct=50,
            flags=VitalsFlag.BUFFERED,
        )
        for i in range(3)
    ]
    data = b"".join(f.encode() for f in frames) + BUFFER_END
    assert decode_buffer(data) == frames
    with pytest.raises(ContractError):
        decode_buffer(data[:-16])  # no end marker
