import struct

import pytest

import keyboard
from keyboard import KeyboardError, pixel_packets, prepare_packet, upload

PIXELS = bytes(115200)


class FakeKeyboard:
    def __init__(self, model=3223, boot=0, accepts_at=1, fail_after=None, short_reply=False):
        self.model, self.boot, self.accepts_at = model, boot, accepts_at
        self.fail_after, self.short_reply = fail_after, short_reply
        self.sent, self.closed = [], False

    def send_feature_report(self, data):
        assert len(data) == 65 and data[0] == 0
        if self.fail_after is not None and len(self.sent) >= self.fail_after:
            return -1
        self.sent.append(bytes(data[1:]))
        return len(data)

    def get_feature_report(self, report_id, size):
        if self.short_reply:
            return []
        reply = bytearray(64)
        reply[0] = self.sent[-1][0]
        if reply[0] == 0x8F:
            struct.pack_into("<I", reply, 1, self.model)
            reply[9] = self.boot
        elif self.commands().count(0xA5) >= self.accepts_at:
            reply[1] = 1
        return [0, *reply]

    def close(self):
        self.closed = True

    def commands(self):
        return [packet[0] for packet in self.sent]


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(keyboard.time, "sleep", lambda seconds: None)


def test_prepare_packet_matches_the_reference_bytes():
    assert prepare_packet(115200)[:20].hex() == "a50002ff00c200970000f0f00000000001000000"


def test_pixel_packets_carry_all_pixels_with_valid_checksums():
    pixels = bytes(i % 251 for i in range(115200))
    packets = pixel_packets(pixels, 1)
    assert len(packets) == 2058
    assert all(len(p) == 64 and p[7] == 255 - (sum(p[:7]) & 255) for p in packets)
    assert packets[300][:7] == bytes([0x25, 1, 2, 255, 300 & 255, 300 >> 8, 56])
    assert b"".join(p[8 : 8 + p[6]] for p in packets) == pixels


def test_upload_identifies_prepares_then_sends_two_frames():
    device = FakeKeyboard()
    upload(PIXELS, lambda: device)
    assert device.commands() == [0x8F, 0xA5] + [0x25] * 4116
    assert device.closed


def test_upload_waits_for_a_busy_keyboard():
    device = FakeKeyboard(accepts_at=5)
    upload(PIXELS, lambda: device)
    assert device.commands().count(0xA5) == 5


@pytest.mark.parametrize(
    "device", [FakeKeyboard(model=3152), FakeKeyboard(boot=1), FakeKeyboard(accepts_at=99), FakeKeyboard(short_reply=True)]
)
def test_no_pixels_are_sent_to_the_wrong_or_unwilling_keyboard(device):
    with pytest.raises(KeyboardError):
        upload(PIXELS, lambda: device)
    assert 0x25 not in device.commands()
    assert device.commands().count(0xA5) <= 48
    assert device.closed


def test_lost_connection_is_reported():
    device = FakeKeyboard(fail_after=1000)
    with pytest.raises(KeyboardError):
        upload(PIXELS, lambda: device)
    assert device.closed


def test_refused_access_is_reported():
    def refuse():
        raise OSError("open failed")

    with pytest.raises(KeyboardError, match="Input Monitoring"):
        upload(PIXELS, refuse)


def test_find_picks_the_command_interface(monkeypatch):
    listed = [
        {"usage_page": 0xFFFF, "usage": 1, "path": b"other"},
        {"usage_page": 0xFFFF, "usage": 2, "path": b"command"},
        {"usage_page": 1, "usage": 6, "path": b"keys"},
    ]
    monkeypatch.setattr(keyboard.hid, "enumerate", lambda vendor, product: listed)
    assert keyboard.find() == b"command"
    monkeypatch.setattr(keyboard.hid, "enumerate", lambda vendor, product: [])
    assert keyboard.find() is None
