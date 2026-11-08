from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, JSONType


class RoomType(Base):
    __tablename__ = "room_types"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="capacity_positive"),
        CheckConstraint("base_price > 0", name="base_price_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    capacity: Mapped[int] = mapped_column(Integer)
    base_price: Mapped[float] = mapped_column(Numeric(10, 2, asdecimal=False))


class MarketEvent(Base):
    __tablename__ = "market_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    type: Mapped[str] = mapped_column(String(40))
    # относительное изменение спроса: 0.3 = +30 %, -0.2 = -20 %
    influence_coefficient: Mapped[float] = mapped_column(Numeric(6, 3, asdecimal=False))

    __table_args__ = (CheckConstraint("influence_coefficient > -1", name="influence_gt_minus1"),)


class Scenario(Base):
    __tablename__ = "scenarios"
    __table_args__ = (CheckConstraint("period_start <= period_end", name="period_valid"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    # {"price_index": 1.0, "sensitivity": 0.5} — цены конкурентов относительно базовых цен отеля
    competitor_params: Mapped[dict | None] = mapped_column(JSONType)
    # базовый рыночный RevPAR; если не задан — вычисляется от базовых цен
    base_market_index: Mapped[float | None] = mapped_column(Numeric(10, 2, asdecimal=False))

    events: Mapped[list["ScenarioEvent"]] = relationship(
        back_populates="scenario", cascade="all, delete-orphan", lazy="selectin"
    )


class ScenarioEvent(Base):
    __tablename__ = "scenario_events"
    __table_args__ = (CheckConstraint("date_start <= date_end", name="dates_valid"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"), index=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("market_events.id", ondelete="RESTRICT"))
    date_start: Mapped[date] = mapped_column(Date)
    date_end: Mapped[date] = mapped_column(Date)

    scenario: Mapped[Scenario] = relationship(back_populates="events")
    event: Mapped[MarketEvent] = relationship(lazy="joined")


class ScenarioAssignment(Base):
    __tablename__ = "scenario_assignments"
    __table_args__ = (
        CheckConstraint(
            "(user_id IS NOT NULL AND group_id IS NULL) OR (user_id IS NULL AND group_id IS NOT NULL)",
            name="single_target",
        ),
        UniqueConstraint("scenario_id", "user_id", name="uq_assignment_user"),
        UniqueConstraint("scenario_id", "group_id", name="uq_assignment_group"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))
    deadline: Mapped[date | None] = mapped_column(Date)

    scenario: Mapped[Scenario] = relationship(lazy="joined")
