from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.scenarios import RoomType, Scenario


class SimSession(Base):
    """Прохождение сценария учеником (таблица sessions)."""

    __tablename__ = "sessions"
    __table_args__ = (
        UniqueConstraint("student_id", "scenario_id", name="uq_session_student_scenario"),
        CheckConstraint("status IN ('setup','active','completed')", name="status_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id", ondelete="RESTRICT"), index=True)
    status: Mapped[str] = mapped_column(String(12), default="setup")
    current_date: Mapped[date] = mapped_column(Date)
    capital: Mapped[float] = mapped_column(Numeric(14, 2, asdecimal=False), default=0)
    initial_capital: Mapped[float] = mapped_column(Numeric(14, 2, asdecimal=False), default=0)
    rng_seed: Mapped[int] = mapped_column(Integer)

    scenario: Mapped[Scenario] = relationship(lazy="joined")


class SessionRoom(Base):
    """Номерной фонд отеля ученика по категориям."""

    __tablename__ = "session_rooms"
    __table_args__ = (
        UniqueConstraint("session_id", "room_type_id", name="uq_session_room"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("fixed_cost >= 0 AND variable_cost >= 0", name="costs_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey("room_types.id", ondelete="RESTRICT"))
    quantity: Mapped[int] = mapped_column(Integer)
    fixed_cost: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))     # за номер в сутки
    variable_cost: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))  # за проданный номер-ночь

    room_type: Mapped[RoomType] = relationship(lazy="joined")


class Price(Base):
    __tablename__ = "prices"
    __table_args__ = (
        UniqueConstraint("session_id", "room_type_id", "date", name="uq_price_day"),
        CheckConstraint("price > 0", name="price_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey("room_types.id", ondelete="RESTRICT"))
    date: Mapped[date] = mapped_column(Date)
    price: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))


class PriceConstraint(Base):
    __tablename__ = "price_constraints"
    __table_args__ = (
        UniqueConstraint("session_id", "room_type_id", name="uq_constraint_room"),
        CheckConstraint("min_los >= 1", name="min_los_valid"),
        CheckConstraint("price_floor > 0 AND price_floor <= price_ceiling", name="bounds_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey("room_types.id", ondelete="RESTRICT"))
    min_los: Mapped[int] = mapped_column(Integer, default=1)
    price_floor: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    price_ceiling: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))


class StepResult(Base):
    __tablename__ = "step_results"
    __table_args__ = (UniqueConstraint("session_id", "room_type_id", "date", name="uq_step_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="RESTRICT"), index=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey("room_types.id", ondelete="RESTRICT"))
    model_id: Mapped[int] = mapped_column(ForeignKey("models.id", ondelete="RESTRICT"), index=True)
    date: Mapped[date] = mapped_column(Date)
    price: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    bookings: Mapped[int] = mapped_column(Integer)
    capacity: Mapped[int] = mapped_column(Integer)
    forecast_demand: Mapped[float] = mapped_column(Numeric(10, 3, asdecimal=False))
    occupancy: Mapped[float] = mapped_column(Numeric(8, 4, asdecimal=False))
    revenue: Mapped[float] = mapped_column(Numeric(14, 2, asdecimal=False))
    adr: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    revpar: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    profit: Mapped[float] = mapped_column(Numeric(14, 2, asdecimal=False))

    room_type: Mapped[RoomType] = relationship(lazy="joined")


class Forecast(Base):
    __tablename__ = "forecasts"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("models.id", ondelete="RESTRICT"), index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    room_type_id: Mapped[int] = mapped_column(ForeignKey("room_types.id", ondelete="RESTRICT"))
    date: Mapped[date] = mapped_column(Date)
    price_input: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))
    expected_demand: Mapped[float] = mapped_column(Numeric(10, 3, asdecimal=False))
