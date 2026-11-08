from sqlalchemy.orm import Session

from app.models import AuditLog


def record(
    db: Session,
    user_id: int | None,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    details: dict | None = None,
) -> None:
    """Добавляет запись аудита в текущую транзакцию (коммитит вызывающий код)."""
    db.add(AuditLog(user_id=user_id, action=action, entity_type=entity_type, entity_id=entity_id, details=details))
