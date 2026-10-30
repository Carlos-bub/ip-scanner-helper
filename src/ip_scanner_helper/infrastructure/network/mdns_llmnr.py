"""Pure-Python DNS wire packet builder and parser for mDNS (UDP 5353) and LLMNR (UDP 5355)."""

from ipaddress import IPv4Address
import re
import struct

DNS_TYPE_A = 1
DNS_TYPE_PTR = 12
DNS_TYPE_TXT = 16
DNS_TYPE_SRV = 33
DNS_CLASS_IN = 1
DNS_QU_BIT = 0x8000

_VALID_HOSTNAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,251}[A-Za-z0-9]$|^[A-Za-z0-9]$")


def encode_dns_name(name: str) -> bytes:
    """Encode a dotted domain name into RFC 1035 wire labels."""
    clean = name.strip().strip(".")
    if not clean:
        return b"\x00"
    parts = []
    for label in clean.split("."):
        encoded = label.encode("utf-8")
        if not 1 <= len(encoded) <= 63:
            raise ValueError(f"Invalid DNS label length: {label!r}")
        parts.append(bytes([len(encoded)]) + encoded)
    parts.append(b"\x00")
    return b"".join(parts)


def decode_dns_name(packet: bytes, offset: int) -> tuple[str, int]:
    """Decode a possibly compressed RFC 1035 domain name with pointer-loop protection."""
    labels = []
    next_offset = None
    visited = set()
    jumps = 0
    length = len(packet)

    while True:
        if offset >= length:
            raise ValueError("Truncated DNS name")
        marker = packet[offset]
        if marker == 0:
            offset += 1
            if next_offset is None:
                next_offset = offset
            break
        if (marker & 0xC0) == 0xC0:
            if offset + 1 >= length:
                raise ValueError("Truncated DNS compression pointer")
            pointer = ((marker & 0x3F) << 8) | packet[offset + 1]
            if pointer in visited or jumps >= 16 or pointer >= length:
                raise ValueError("Invalid or cyclic DNS compression pointer")
            visited.add(pointer)
            jumps += 1
            if next_offset is None:
                next_offset = offset + 2
            offset = pointer
            continue
        if marker & 0xC0:
            raise ValueError("Unsupported DNS label type")
        offset += 1
        if offset + marker > length:
            raise ValueError("Truncated DNS label")
        labels.append(packet[offset:offset + marker].decode("utf-8", errors="replace"))
        offset += marker

    return ".".join(labels), (next_offset if next_offset is not None else offset)


def build_reverse_ptr_query(ip: str, *, transaction_id: int = 0x4D44, unicast_response: bool = True) -> bytes:
    """Build an IPv4 reverse PTR query packet for mDNS (UDP 5353) or LLMNR (UDP 5355)."""
    reverse_name = IPv4Address(ip).reverse_pointer
    header = struct.pack("!HHHHHH", transaction_id & 0xFFFF, 0x0000, 1, 0, 0, 0)
    qclass = (DNS_CLASS_IN | DNS_QU_BIT) if unicast_response else DNS_CLASS_IN
    question = encode_dns_name(reverse_name) + struct.pack("!HH", DNS_TYPE_PTR, qclass)
    return header + question


def _clean_candidate(raw: str) -> str | None:
    candidate = (raw or "").strip().rstrip(".")
    if not candidate or len(candidate) > 253 or candidate.startswith("_"):
        return None
    if any(ord(ch) < 32 or ch.isspace() for ch in candidate):
        return None
    try:
        IPv4Address(candidate)
        return None
    except ValueError:
        pass
    if "._" in candidate:
        # A service instance is not the hostname requested by a reverse lookup.
        return None
    if not _VALID_HOSTNAME.fullmatch(candidate):
        return None
    return candidate


def parse_dns_name_response(packet: bytes, *, expected_ip: str, expected_id: int,
                            allow_zero_id: bool = False, allow_zero_ttl: bool = False) -> str | None:
    """Accept only live IN/PTR answers for the exact IPv4 address requested.

    Additional A/SRV records and DNS-SD instances are not answers to this query.
    Parse the whole packet before returning, so a malformed suffix cannot turn
    an otherwise invalid response into an identification.
    """
    if not isinstance(packet, (bytes, bytearray)) or len(packet) < 12:
        return None
    tx_id, flags, qdcount, ancount, nscount, arcount = struct.unpack("!HHHHHH", packet[:12])
    if not (flags & 0x8000) or (flags & 0x000F) != 0 or flags & 0x0200:
        return None
    if expected_id is not None and tx_id != expected_id and not (allow_zero_id and tx_id == 0):
        return None
    total_rr = ancount + nscount + arcount
    if not 0 < total_rr <= 64 or qdcount > 16:
        return None

    offset = 12
    try:
        reverse_name = IPv4Address(expected_ip).reverse_pointer.casefold()
        for _ in range(qdcount):
            _, offset = decode_dns_name(packet, offset)
            if offset + 4 > len(packet):
                return None
            offset += 4

        direct_ptr = None

        for index in range(total_rr):
            if offset >= len(packet):
                return None
            rr_name, offset = decode_dns_name(packet, offset)
            if offset + 10 > len(packet):
                return None
            rtype, rclass, ttl, rdlength = struct.unpack("!HHIH", packet[offset:offset + 10])
            rdata_start = offset + 10
            offset = rdata_start + rdlength
            if offset > len(packet):
                return None

            if (index < ancount and rtype == DNS_TYPE_PTR and (rclass & 0x7FFF) == DNS_CLASS_IN
                    and (ttl > 0 or allow_zero_ttl) and rr_name.casefold() == reverse_name and rdlength >= 1):
                target, end = decode_dns_name(packet, rdata_start)
                if end != offset:
                    return None
                cleaned = _clean_candidate(target)
                if cleaned and direct_ptr is None:
                    direct_ptr = cleaned

        return direct_ptr
    except ValueError:
        return None
