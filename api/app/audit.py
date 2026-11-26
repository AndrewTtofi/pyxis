from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def record(
    db: Session,
    *,
    actor: str,
    action: str,
    summary: str = "",
    summary_el: str = "",
    entity_type: str | None = None,
    entity_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an audit entry. The caller commits (so the entry lands with the change it logs)."""
    entry = AuditLog(
        actor=actor,
        action=action,
        summary=summary,
        entity_type=entity_type,
        entity_id=entity_id,
        details=_redact({**(details or {}), **({"summary_el": summary_el} if summary_el else {})}),
    )
    db.add(entry)
    return entry


_SECRET_KEYS = ("token", "secret", "password", "code", "authorization", "api_key")


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: "***" if any(s in k.lower() for s in _SECRET_KEYS) else _redact(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact(v) for v in value]
    return value
