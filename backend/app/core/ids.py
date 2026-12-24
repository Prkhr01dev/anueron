import secrets
import time
from uuid import UUID


def new_id() -> UUID:
    """UUIDv7: time-ordered, so new rows land at the end of the index. Python 3.12 has none."""
    value = (time.time_ns() // 1_000_000) << 80 | secrets.randbits(80)
    value = value & ~(0xF << 76) | 0x7 << 76
    value = value & ~(0x3 << 62) | 0x2 << 62
    return UUID(int=value)
