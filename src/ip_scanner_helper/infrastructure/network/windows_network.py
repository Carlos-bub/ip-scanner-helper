"""Small, explicitly typed Windows IP Helper adapter. No DLL load at import."""

import ctypes
from functools import lru_cache
from ipaddress import IPv4Address
import os
import socket
import struct


class EchoReplyHeader(ctypes.Structure):
    # Read the fixed-width prefix plus Options.Ttl after the native Data pointer.
    # Pointers themselves are never dereferenced.
    _fields_ = [("address", ctypes.c_uint32), ("status", ctypes.c_uint32),
                ("round_trip_ms", ctypes.c_uint32), ("data_size", ctypes.c_uint16),
                ("reserved", ctypes.c_uint16), ("data_ptr", ctypes.c_void_p),
                ("ttl", ctypes.c_uint8), ("tos", ctypes.c_uint8),
                ("flags", ctypes.c_uint8), ("options_size", ctypes.c_uint8)]


class IpNetRow(ctypes.Structure):
    _fields_ = [("index", ctypes.c_uint32), ("phys_len", ctypes.c_uint32),
                ("phys", ctypes.c_ubyte * 8), ("addr", ctypes.c_uint32),
                ("kind", ctypes.c_uint32)]


@lru_cache(maxsize=1)
def _icmp_api():
    if os.name != "nt":
        raise OSError("Windows ICMP API is unavailable")
    api = ctypes.WinDLL("iphlpapi.dll", use_last_error=True)
    api.IcmpCreateFile.argtypes = []
    api.IcmpCreateFile.restype = ctypes.c_void_p
    api.IcmpCloseHandle.argtypes = [ctypes.c_void_p]
    api.IcmpCloseHandle.restype = ctypes.c_int32
    api.IcmpSendEcho.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p,
                                ctypes.c_uint16, ctypes.c_void_p, ctypes.c_void_p,
                                ctypes.c_uint32, ctypes.c_uint32]
    api.IcmpSendEcho.restype = ctypes.c_uint32
    return api


@lru_cache(maxsize=1)
def _arp_table_api():
    if os.name != "nt":
        raise OSError("Windows ARP table API is unavailable")
    api = ctypes.WinDLL("iphlpapi.dll", use_last_error=True)
    api.GetIpNetTable.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32), ctypes.c_int32]
    api.GetIpNetTable.restype = ctypes.c_uint32
    return api


def get_ipv4_arp_table():
    """Read valid unicast IPv4 ARP cache entries via GetIpNetTable without spawning arp.exe."""
    api = _arp_table_api()
    size = ctypes.c_uint32(16384)
    for _ in range(3):
        if not 0 < size.value <= 16 * 1024 * 1024:
            raise OSError("Invalid Windows ARP table buffer size")
        buffer = ctypes.create_string_buffer(size.value)
        status = api.GetIpNetTable(buffer, ctypes.byref(size), 1)
        if status == 122:  # ERROR_INSUFFICIENT_BUFFER
            continue
        if status in (232, 1168):  # ERROR_NO_DATA / ERROR_NOT_FOUND
            return {}
        if status != 0:
            raise OSError(status, "GetIpNetTable failed")
        header_size = ctypes.sizeof(ctypes.c_uint32)
        if len(buffer) < header_size:
            raise OSError("Truncated Windows ARP table header")
        count = ctypes.c_uint32.from_buffer(buffer).value
        required = header_size + count * ctypes.sizeof(IpNetRow)
        if count > 65536 or len(buffer) < required:
            raise OSError("Invalid Windows ARP table entry count")
        entries = {}
        for row in (IpNetRow * count).from_buffer(buffer, header_size):
            if row.kind not in (3, 4) or row.phys_len != 6:
                continue
            mac_bytes = bytes(row.phys[:6])
            if not any(mac_bytes) or (mac_bytes[0] & 1):
                continue
            ip = IPv4Address(struct.pack("<I", row.addr))
            if ip.is_unspecified or ip.is_loopback or ip.is_multicast:
                continue
            ip_str = str(ip)
            if ip_str not in entries or row.kind == 3:
                entries[ip_str] = ":".join(f"{b:02X}" for b in mac_bytes)
        return entries
    raise OSError("ARP table kept growing during enumeration")


def ping_ipv4(ip, timeout_ms=500, *, include_ttl=False):
    """Return the native RTT (and optional IPv4 TTL), keeping sub-ms values as a bound.

    A timeout or unsuccessful ICMP status returns absence of evidence. API
    unavailability raises OSError so the caller can use its bounded CLI fallback.
    """
    ip = str(IPv4Address(ip))
    if not 1 <= timeout_ms <= 30000:
        raise ValueError("ICMP timeout must be between 1 and 30000 ms")
    destination = struct.unpack("<I", socket.inet_aton(ip))[0]
    api = _icmp_api()
    handle = api.IcmpCreateFile()
    if handle in (None, 0, ctypes.c_void_p(-1).value):
        raise OSError("Could not create an ICMP handle")
    try:
        payload = ctypes.create_string_buffer(b"IPScannerHelper")
        # Enough for either reply layout, request payload and ICMP error data.
        reply = ctypes.create_string_buffer(512)
        count = api.IcmpSendEcho(handle, destination, payload, len(payload) - 1,
                                 None, reply, len(reply), timeout_ms)
        if count:
            header = EchoReplyHeader.from_buffer(reply)
            if header.status == 0 and header.address == destination:
                rtt = float(header.round_trip_ms) if header.round_trip_ms else "< 1 ms"
                ttl = int(header.ttl) if 1 <= int(header.ttl) <= 255 else None
                return (True, rtt, ttl) if include_ttl else (True, rtt)
        return (False, None, None) if include_ttl else (False, None)
    finally:
        api.IcmpCloseHandle(handle)
