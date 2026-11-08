from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, JSONType


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (CheckConstraint("status IN ('validated','rejected')", name="status_valid"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    upload_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    status: Mapped[str] = mapped_column(String(12))
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    error_report: Mapped[list | None] = mapped_column(JSONType)


class HistoricalBooking(Base):
    __tablename__ = "historical_bookings"
    __table_args__ = (
        CheckConstraint("booking_depth >= 0", name="depth_non_negative"),
        CheckConstraint("stay_length >= 1", name="stay_positive"),
        CheckConstraint("price > 0", name="price_positive"),
        Index("ix_hist_dataset_checkin", "dataset_id", "checkin_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="CASCADE"))
    checkin_date: Mapped[date] = mapped_column(Date)
    booking_depth: Mapped[int] = mapped_column(Integer)
    price: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    stay_length: Mapped[int] = mapped_column(Integer)
    is_cancelled: Mapped[bool] = mapped_column(Boolean, default=False)


class MLModel(Base):
    """Версия обученной модели (таблица models)."""

    __tablename__ = "models"
    __table_args__ = (
        CheckConstraint("status IN ('training','trained','failed','cancelled','retired')", name="status_valid"),
        CheckConstraint("artifact_sha256 IS NULL OR length(artifact_sha256) = 64", name="sha256_length"),
        # не более одной активной версии — гарантируется на уровне БД
        Index(
            "uq_models_single_active",
            "is_active",
            unique=True,
            postgresql_where=text("is_active"),
            sqlite_where=text("is_active = 1"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(String(30), unique=True)
    algorithm: Mapped[str] = mapped_column(String(40))
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id", ondelete="RESTRICT"))
    train_date: Mapped[datetime | None] = mapped_column(DateTime)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(12), default="training")
    artifact_path: Mapped[str | None] = mapped_column(String(300))
    artifact_sha256: Mapped[str | None] = mapped_column(String(64))
    feature_schema: Mapped[dict | None] = mapped_column(JSONType)
    hyperparams: Mapped[dict | None] = mapped_column(JSONType)


class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("models.id", ondelete="CASCADE"), index=True)
    mae: Mapped[float] = mapped_column(Numeric(12, 4, asdecimal=False))
    rmse: Mapped[float] = mapped_column(Numeric(12, 4, asdecimal=False))
    calc_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class FeatureImportance(Base):
    __tablename__ = "feature_importance"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("models.id", ondelete="CASCADE"), index=True)
    feature_name: Mapped[str] = mapped_column(String(60))
    importance_value: Mapped[float] = mapped_column(Numeric(12, 6, asdecimal=False))


class Job(Base):
    """Фоновая задача (обучение модели). Статус хранится в БД и переживает перезапуск."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status IN ('queued','running','completed','failed','cancelled')", name="status_valid"),
        CheckConstraint("type IN ('train')", name="type_valid"),
        CheckConstraint("attempt >= 0", name="attempt_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(12), default="queued", index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("datasets.id", ondelete="SET NULL"))
    model_id: Mapped[int | None] = mapped_column(ForeignKey("models.id", ondelete="SET NULL"))
    attempt: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    error_code: Mapped[str | None] = mapped_column(String(60))
    error_message: Mapped[str | None] = mapped_column(Text)
