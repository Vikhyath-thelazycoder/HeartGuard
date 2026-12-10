"""Bluetooth data contract between the ESP32 kit and the app (docs/28 §4, T-18.3).

Every frame is little-endian with a fixed layout. The Kotlin app mirrors these classes and
decodes the same byte vectors (``tests/fixtures/iot/contract_vectors.json``), so both sides
are tested against one source of truth.
"""

from __future__ import annotations

import struct
from enum import IntEnum, IntFlag
from typing import ClassVar, Self

from pydantic import BaseModel, ConfigDict, Field

from heartguard.errors import ContractError

SERVICE_UUID = "6e48a000-1f6b-4d4c-9b1a-4865617274a1"
CHARACTERISTIC_UUIDS = {
    "vitals": "6e48a001-1f6b-4d4c-9b1a-4865617274a1",
    "event": "6e48a002-1f6b-4d4c-9b1a-4865617274a1",
    "ecg": "6e48a003-1f6b-4d4c-9b1a-4865617274a1",
    "control": "6e48a004-1f6b-4d4c-9b1a-4865617274a1",
    "buffer": "6e48a005-1f6b-4d4c-9b1a-4865617274a1",
}
# ECG frames are 44 bytes, above the 20-byte default BLE payload: the app requests MTU 247.
REQUIRED_MTU = 247
BUFFER_END = b"\xff" * 16


class VitalsFlag(IntFlag):
    NONE = 0
    FALL_CANDIDATE = 1
    BUFFERED = 2
    LEADS_OFF = 4


class EventType(IntEnum):
    FALL_CANDIDATE = 1
    SENSOR_OFF = 2
    LOW_BATTERY = 3
    BUFFER_FULL = 4


class ControlCommand(IntEnum):
    START_ECG = 1
    STOP_ECG = 2
    TIME_SYNC = 3
    REQUEST_BUFFER = 4


class _Frame(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    LAYOUT: ClassVar[struct.Struct]

    def _values(self) -> tuple[int, ...]:
        raise NotImplementedError

    def encode(self) -> bytes:
        return self.LAYOUT.pack(*self._values())

    @classmethod
    def decode(cls, data: bytes) -> Self:
        if len(data) != cls.LAYOUT.size:
            raise ContractError(
                f"{cls.__name__}: expected {cls.LAYOUT.size} bytes, got {len(data)}"
            )
        try:
            return cls._from_values(cls.LAYOUT.unpack(data))
        except ValueError as exc:  # pydantic range checks
            raise ContractError(f"{cls.__name__}: field out of range") from exc

    @classmethod
    def _from_values(cls, values: tuple[int, ...]) -> Self:
        raise NotImplementedError


class VitalsFrame(_Frame):
    """1 Hz reading. ``hr_bpm``/``spo2_pct`` 0 means no value; motion is the peak resultant
    acceleration in the last second (about 1.00 g at rest)."""

    LAYOUT: ClassVar[struct.Struct] = struct.Struct("<IIBBBBHBB")  # 16 bytes

    seq: int = Field(ge=0, lt=2**32 - 1)  # 0xFFFFFFFF is reserved for BUFFER_END
    device_time_ms: int = Field(ge=0, lt=2**32)
    hr_bpm: int = Field(ge=0, le=250)
    spo2_pct: int = Field(ge=0, le=100)
    signal_quality: int = Field(ge=0, le=100)
    contact: bool
    motion_g_x100: int = Field(ge=0, le=1600)  # MPU6050 ±16 g range
    battery_pct: int = Field(ge=0, le=100)
    flags: VitalsFlag = VitalsFlag.NONE

    @property
    def motion_g(self) -> float:
        return self.motion_g_x100 / 100

    def _values(self) -> tuple[int, ...]:
        return (
            self.seq,
            self.device_time_ms,
            self.hr_bpm,
            self.spo2_pct,
            self.signal_quality,
            int(self.contact),
            self.motion_g_x100,
            self.battery_pct,
            int(self.flags),
        )

    @classmethod
    def _from_values(cls, v: tuple[int, ...]) -> Self:
        if v[5] not in (0, 1) or v[8] & ~0b111:
            raise ValueError("contact or flags out of range")
        return cls(
            seq=v[0],
            device_time_ms=v[1],
            hr_bpm=v[2],
            spo2_pct=v[3],
            signal_quality=v[4],
            contact=bool(v[5]),
            motion_g_x100=v[6],
            battery_pct=v[7],
            flags=VitalsFlag(v[8]),
        )


class EventFrame(_Frame):
    LAYOUT: ClassVar[struct.Struct] = struct.Struct("<IIBH")  # 11 bytes

    seq: int = Field(ge=0, lt=2**32)
    device_time_ms: int = Field(ge=0, lt=2**32)
    type: EventType
    value: int = Field(ge=0, lt=2**16)

    def _values(self) -> tuple[int, ...]:
        return (self.seq, self.device_time_ms, int(self.type), self.value)

    @classmethod
    def _from_values(cls, v: tuple[int, ...]) -> Self:
        return cls(seq=v[0], device_time_ms=v[1], type=EventType(v[2]), value=v[3])


class EcgFrame(_Frame):
    """20 consecutive ADC samples of one 30-second recording."""

    SAMPLES: ClassVar[int] = 20
    LAYOUT: ClassVar[struct.Struct] = struct.Struct("<HH20h")  # 44 bytes

    recording_id: int = Field(ge=0, lt=2**16)
    frame: int = Field(ge=0, lt=2**16)
    samples: tuple[int, ...] = Field(min_length=20, max_length=20)

    def _values(self) -> tuple[int, ...]:
        return (self.recording_id, self.frame, *self.samples)

    @classmethod
    def _from_values(cls, v: tuple[int, ...]) -> Self:
        return cls(recording_id=v[0], frame=v[1], samples=tuple(v[2:]))


class ControlFrame(_Frame):
    LAYOUT: ClassVar[struct.Struct] = struct.Struct("<BI")  # 5 bytes

    cmd: ControlCommand
    arg: int = Field(default=0, ge=0, lt=2**32)

    def _values(self) -> tuple[int, ...]:
        return (int(self.cmd), self.arg)

    @classmethod
    def _from_values(cls, v: tuple[int, ...]) -> Self:
        return cls(cmd=ControlCommand(v[0]), arg=v[1])


def decode_buffer(data: bytes) -> list[VitalsFrame]:
    """Decode a buffer replay: whole vitals records followed by ``BUFFER_END``."""
    size = VitalsFrame.LAYOUT.size
    if len(data) % size or not data.endswith(BUFFER_END):
        raise ContractError("buffer replay must be whole 16-byte records ending with the marker")
    return [VitalsFrame.decode(data[i : i + size]) for i in range(0, len(data) - size, size)]
