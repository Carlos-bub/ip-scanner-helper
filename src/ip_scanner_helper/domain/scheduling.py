"""Supported local recurrence intervals, in minutes."""

SCHEDULE_INTERVALS = (0, 15, 30, 60, 360, 1440)


def validate_interval(minutes):
    if isinstance(minutes, bool) or not isinstance(minutes, int) or minutes not in SCHEDULE_INTERVALS:
        raise ValueError("Intervalo inválido. Use desativado, 15 min, 30 min, 1 h, 6 h ou diário.")
    return minutes
