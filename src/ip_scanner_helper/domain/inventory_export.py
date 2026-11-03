"""Spreadsheet rows cover the collected scope without inventing observations."""

from ipaddress import IPv4Address


def spreadsheet_rows(devices, targets=()):
    observed = {str(IPv4Address(device["ip"])): dict(device) for device in devices}
    addresses = {str(IPv4Address(ip)) for ip in targets} or set(observed)
    return [dict(observed.get(ip, {}), ip=ip) for ip in sorted(addresses, key=IPv4Address)]
