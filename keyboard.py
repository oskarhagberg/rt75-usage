"""Uploads a picture to an Epomaker RT75 over USB.

Only three commands exist here: identify, prepare a picture, and send its pixels. The keyboard
also has commands for factory reset, flash erase and firmware updates; they are left out on purpose.

The protocol was worked out by https://github.com/ramarivera/epomaker-driver-linux and
https://github.com/Fasad1987/epomaker-screen.
"""

import struct
import time
from collections.abc import Callable
from typing import Protocol

import hid

VENDOR, PRODUCT = 0x3151, 0x5002  # shared by several Epomaker models
RT75 = 3223  # the model's internal ID
IDENTIFY, PREPARE, PIXELS = 0x8F, 0xA5, 0x25

SIZE = 240
FRAMES = 2  # the shortest animation; the keyboard treats it as a page of its own
FRAME_DELAY = 255  # ms
CHUNK = 56
PACKET_DELAY = 0.002  # the vendor's own pace; there is no flow control
PREPARE_ATTEMPTS = 48  # about 10 seconds


class KeyboardError(Exception):
    pass


class Device(Protocol):
    def send_feature_report(self, data: bytes) -> int: ...
    def get_feature_report(self, report_id: int, size: int) -> list[int]: ...
    def close(self) -> None: ...


def _packet(header: list[int], payload: bytes = b"") -> bytes:
    packet = bytearray(64)
    packet[: len(header)] = bytes(header)
    packet[7] = 255 - (sum(packet[:7]) & 255)
    packet[8 : 8 + len(payload)] = payload
    return bytes(packet)


def prepare_packet(size: int) -> bytes:
    """Announces a full-screen animation whose frames are ``size`` bytes each."""
    box = bytes([0, 0, SIZE, SIZE, 0, 0, 0, 0])
    return _packet([PREPARE, 0, FRAMES, FRAME_DELAY, size & 255, size >> 8 & 255], box + bytes([size >> 16]))


def pixel_packets(pixels: bytes, frame: int) -> list[bytes]:
    chunks = [pixels[i : i + CHUNK] for i in range(0, len(pixels), CHUNK)]
    return [
        _packet([PIXELS, frame, FRAMES, FRAME_DELAY, i & 255, i >> 8, len(chunk)], chunk)
        for i, chunk in enumerate(chunks)
    ]


def find() -> bytes | None:
    """Path of the command interface, or None when no such keyboard is on USB."""
    for info in hid.enumerate(VENDOR, PRODUCT):
        if (info["usage_page"], info["usage"]) == (0xFFFF, 2):
            return info["path"]
    return None


def open_path(path: bytes) -> Device:
    device = hid.device()
    device.open_path(path)
    return device


def _send(device: Device, packet: bytes) -> None:
    if device.send_feature_report(b"\0" + packet) < 0:
        raise KeyboardError("the keyboard stopped responding")


def _ask(device: Device, packet: bytes, wait: float) -> bytes:
    _send(device, packet)
    time.sleep(wait)
    reply = bytes(device.get_feature_report(0, 65))[1:]
    if len(reply) != 64:
        raise KeyboardError("the keyboard sent an incomplete reply")
    return reply


def _check_model(device: Device) -> None:
    reply = _ask(device, _packet([IDENTIFY]), 0.05)
    model = struct.unpack_from("<I", reply, 1)[0]
    if reply[0] != IDENTIFY or model != RT75:
        raise KeyboardError(f"this is not an RT75 (internal ID {model})")
    if reply[9] == 1:
        raise KeyboardError("the keyboard is in firmware update mode")


def _prepare(device: Device, size: int) -> None:
    for _ in range(PREPARE_ATTEMPTS):
        reply = _ask(device, prepare_packet(size), 0.1)
        if reply[:2] == bytes([PREPARE, 1]):
            time.sleep(0.1)
            return
        time.sleep(0.1)
    raise KeyboardError("the keyboard did not accept the picture")


def upload(pixels: bytes, open_device: Callable[[], Device]) -> None:
    try:
        device = open_device()
    except OSError as error:
        raise KeyboardError(
            f"could not open the keyboard ({error}). If it is plugged in, allow access under "
            "System Settings > Privacy & Security > Input Monitoring"
        ) from error
    try:
        _check_model(device)
        _prepare(device, len(pixels))
        for frame in range(FRAMES):
            for packet in pixel_packets(pixels, frame):
                _send(device, packet)
                time.sleep(PACKET_DELAY)
    except (OSError, ValueError) as error:
        raise KeyboardError(f"lost the keyboard: {error}") from error
    finally:
        device.close()
