from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Engine,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
)

# Минимальное описание таблиц backend: только те колонки, с которыми работает сервис.
metadata = MetaData()

historical_bookings = Table(
    "historical_bookings",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("dataset_id", Integer, nullable=False),
    Column("checkin_date", Date, nullable=False),
    Column("booking_depth", Integer, nullable=False),
    Column("price", Float, nullable=False),
    Column("stay_length", Integer, nullable=False),
    Column("is_cancelled", Boolean, nullable=False),
)

models = Table(
    "models",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("version", String(30)),
    Column("algorithm", String(40)),
    Column("dataset_id", Integer),
    Column("train_date", DateTime),
    Column("is_active", Boolean, default=False),
    Column("status", String(12)),
    Column("artifact_path", String(300)),
    Column("artifact_sha256", String(64)),
    Column("feature_schema", JSON),
    Column("hyperparams", JSON),
)

model_metrics = Table(
    "model_metrics",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("model_id", Integer, nullable=False),
    Column("mae", Float, nullable=False),
    Column("rmse", Float, nullable=False),
    Column("calc_date", DateTime),
)

feature_importance = Table(
    "feature_importance",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("model_id", Integer, nullable=False),
    Column("feature_name", String(60), nullable=False),
    Column("importance_value", Float, nullable=False),
)

jobs = Table(
    "jobs",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("type", String(20)),
    Column("status", String(12)),
    Column("created_by", Integer),
    Column("dataset_id", Integer),
    Column("model_id", Integer),
    Column("attempt", Integer, default=0),
    Column("created_at", DateTime),
    Column("started_at", DateTime),
    Column("finished_at", DateTime),
    Column("error_code", String(60)),
    Column("error_message", Text),
)


def create_db_engine(database_url: str) -> Engine:
    return create_engine(database_url, pool_pre_ping=True)
