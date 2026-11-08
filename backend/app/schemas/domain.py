from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- справочники
class RoomTypeIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    capacity: int = Field(gt=0, le=20)
    base_price: float = Field(gt=0, le=100000)


class RoomTypeOut(ORM, RoomTypeIn):
    id: int


class MarketEventIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: str = Field(min_length=1, max_length=40)
    influence_coefficient: float = Field(gt=-1, le=5)


class MarketEventOut(ORM, MarketEventIn):
    id: int


# ---- сценарии
class CompetitorParams(BaseModel):
    price_index: float = Field(default=1.0, gt=0, le=5)
    sensitivity: float = Field(default=0.5, ge=0, le=3)


class ScenarioEventIn(BaseModel):
    event_id: int
    date_start: date
    date_end: date

    @model_validator(mode="after")
    def _dates(self):
        if self.date_start > self.date_end:
            raise ValueError("Дата начала события позже даты окончания")
        return self


class ScenarioEventOut(ORM):
    id: int
    event_id: int
    date_start: date
    date_end: date
    event: MarketEventOut


class ScenarioIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=4000)
    period_start: date
    period_end: date
    competitor_params: CompetitorParams | None = None
    base_market_index: float | None = Field(default=None, gt=0)
    events: list[ScenarioEventIn] = []

    @model_validator(mode="after")
    def _period(self):
        if self.period_start > self.period_end:
            raise ValueError("Начало периода позже его окончания")
        if (self.period_end - self.period_start).days > 365:
            raise ValueError("Период сценария не может превышать 366 суток")
        for ev in self.events:
            if ev.date_start < self.period_start or ev.date_end > self.period_end:
                raise ValueError("Событие выходит за период сценария")
        return self


class ScenarioOut(ORM):
    id: int
    name: str
    description: str | None
    period_start: date
    period_end: date
    author_id: int
    competitor_params: dict | None
    base_market_index: float | None
    events: list[ScenarioEventOut]


class AssignIn(BaseModel):
    user_id: int | None = None
    group_id: int | None = None
    deadline: date | None = None

    @model_validator(mode="after")
    def _one_target(self):
        if (self.user_id is None) == (self.group_id is None):
            raise ValueError("Укажите ровно одного получателя: ученика или группу")
        return self


class AssignmentOut(ORM):
    id: int
    scenario_id: int
    user_id: int | None
    group_id: int | None
    deadline: date | None


class MyScenarioOut(BaseModel):
    scenario: ScenarioOut
    deadline: date | None
    session_id: int | None
    session_status: str | None


# ---- сеансы
class SessionCreate(BaseModel):
    scenario_id: int


class RoomIn(BaseModel):
    room_type_id: int
    quantity: int = Field(gt=0, le=1000)
    fixed_cost: float = Field(ge=0, le=100000)
    variable_cost: float = Field(ge=0, le=100000)


class HotelIn(BaseModel):
    starting_capital: float = Field(ge=0, le=1_000_000_000)
    rooms: list[RoomIn] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique(self):
        ids = [r.room_type_id for r in self.rooms]
        if len(ids) != len(set(ids)):
            raise ValueError("Категория номеров указана более одного раза")
        return self


class RoomOut(ORM):
    room_type_id: int
    quantity: int
    fixed_cost: float
    variable_cost: float
    room_type: RoomTypeOut


class SessionOut(ORM):
    id: int
    student_id: int
    scenario_id: int
    status: str
    current_date: date
    capital: float
    initial_capital: float
    scenario: ScenarioOut


class PriceSetIn(BaseModel):
    room_type_id: int
    date_from: date
    date_to: date
    price: float = Field(gt=0, le=1_000_000)

    @model_validator(mode="after")
    def _range(self):
        if self.date_from > self.date_to:
            raise ValueError("Дата начала диапазона позже даты окончания")
        if (self.date_to - self.date_from).days > 366:
            raise ValueError("Диапазон дат не может превышать 367 суток")
        return self


class PriceOut(ORM):
    room_type_id: int
    date: date
    price: float


class ConstraintIn(BaseModel):
    room_type_id: int
    min_los: int = Field(ge=1, le=30)
    price_floor: float = Field(gt=0)
    price_ceiling: float = Field(gt=0)

    @model_validator(mode="after")
    def _bounds(self):
        if self.price_floor > self.price_ceiling:
            raise ValueError("Нижняя граница цены не может превышать верхнюю")
        return self


class ConstraintOut(ORM):
    room_type_id: int
    min_los: int
    price_floor: float
    price_ceiling: float


class ForecastIn(BaseModel):
    room_type_id: int
    date_from: date
    date_to: date
    price: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _range(self):
        if self.date_from > self.date_to:
            raise ValueError("Дата начала диапазона позже даты окончания")
        if (self.date_to - self.date_from).days > 60:
            raise ValueError("Прогноз запрашивается не более чем на 61 сутки")
        return self


class ForecastPoint(BaseModel):
    date: date
    price: float
    expected_demand: float
    expected_occupancy: float
    elasticity: float


class ForecastOut(BaseModel):
    model_id: int
    model_version: str
    points: list[ForecastPoint]


class StepResultOut(ORM):
    date: date
    room_type_id: int
    price: float
    bookings: int
    capacity: int
    forecast_demand: float
    occupancy: float
    revenue: float
    adr: float
    revpar: float
    profit: float
    model_id: int


class StepOut(BaseModel):
    date: date
    status: str
    next_date: date
    capital: float
    results: list[StepResultOut]


class MetricsPoint(BaseModel):
    date: date
    bookings: int
    capacity: int
    occupancy: float
    adr: float
    revpar: float
    revenue: float
    profit: float


class Totals(BaseModel):
    days: int
    bookings: int
    revenue: float
    profit: float
    occupancy: float
    adr: float
    revpar: float


class MetricsOut(BaseModel):
    points: list[MetricsPoint]
    totals: Totals


class RoomBreakdown(BaseModel):
    room_type_id: int
    room_type: str
    totals: Totals


class ReportOut(BaseModel):
    session_id: int
    scenario_name: str
    period_start: date
    period_end: date
    totals: Totals
    market_revpar: float
    revpar_vs_market: float
    forecast_mae: float
    by_room_type: list[RoomBreakdown]
    final_capital: float
    initial_capital: float


class LeaderboardRow(BaseModel):
    rank: int
    student_id: int
    full_name: str
    session_id: int
    status: str
    days_played: int
    profit: float
    revpar: float
    occupancy: float


class DecisionRow(BaseModel):
    date: date
    room_type_id: int
    room_type: str
    price: float
    bookings: int
    occupancy: float
    revenue: float
    profit: float
    forecast_demand: float


# ---- данные и модели
class DatasetOut(ORM):
    id: int
    name: str
    uploader_id: int
    upload_date: datetime
    status: str
    row_count: int
    error_report: list | None


class MonthStat(BaseModel):
    month: int
    bookings: int
    cancel_rate: float
    avg_lead_time: float
    avg_price: float


class DatasetStats(BaseModel):
    dataset_id: int
    rows: int
    cancel_rate: float
    date_from: date | None
    date_to: date | None
    by_month: list[MonthStat]


Algorithm = Literal["ridge", "random_forest", "gradient_boosting"]


class TrainIn(BaseModel):
    dataset_id: int
    algorithm: Algorithm
    hyperparams: dict | None = None


class ModelOut(ORM):
    id: int
    version: str
    algorithm: str
    dataset_id: int
    train_date: datetime | None
    is_active: bool
    status: str
    feature_schema: dict | None
    hyperparams: dict | None
    artifact_sha256: str | None


class ModelMetricOut(ORM):
    model_id: int
    mae: float
    rmse: float
    calc_date: datetime


class ImportanceOut(ORM):
    feature_name: str
    importance_value: float


class JobOut(ORM):
    id: int
    type: str
    status: str
    created_by: int
    dataset_id: int | None
    model_id: int | None
    attempt: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error_code: str | None
    error_message: str | None


class TrainOut(BaseModel):
    job: JobOut
    model: ModelOut
