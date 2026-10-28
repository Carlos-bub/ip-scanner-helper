"""Retention and observation age never establish ownership or availability of IPs."""

from datetime import datetime, timedelta, timezone

RETENTION_DAYS = (0, 30, 60, 90, 180, 365)
AGING_DAYS = (15, 30, 60, 90)


def validate_retention(days):
    if isinstance(days, bool) or not isinstance(days, int) or days not in RETENTION_DAYS:
        raise ValueError("Retenção inválida. Use desativada, 30, 60, 90, 180 ou 365 dias.")
    return days


def validate_aging(days):
    if isinstance(days, bool) or not isinstance(days, int) or days not in AGING_DAYS:
        raise ValueError("Prazo de observação inválido. Use 15, 30, 60 ou 90 dias.")
    return days


def utc_date(value):
    instant = datetime.fromisoformat(value)
    if instant.tzinfo is None or instant.utcoffset() is None:
        raise ValueError("Informe uma data com fuso horário.")
    return instant.astimezone(timezone.utc)


def expired_session(snapshot, days, now):
    validate_retention(days)
    if not days or snapshot["status"] == "running" or not snapshot.get("finished_at"):
        return False
    cutoff = utc_date(now) - timedelta(days=days)
    return max(utc_date(snapshot["started_at"]), utc_date(snapshot["finished_at"])) < cutoff


def observation_age(last_record, as_of, days):
    validate_aging(days)
    result = {"last_record": last_record or "", "age_days": None, "aged": False,
              "age_label": "Sem registro anterior no histórico retido"}
    if last_record:
        age = (utc_date(as_of) - utc_date(last_record)).total_seconds()
        if age >= 0:
            whole_days = int(age // 86400)
            result.update(age_days=whole_days, aged=whole_days >= days,
                          age_label=f"Último registro há {whole_days} dias" + (" · observação antiga" if whole_days >= days else ""))
    return result
