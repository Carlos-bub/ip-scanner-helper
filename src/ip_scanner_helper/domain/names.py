"""A local name and the protocol that actually supplied it."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class LocalName:
    name: str
    source: Literal["NetBIOS", "mDNS", "LLMNR"]
