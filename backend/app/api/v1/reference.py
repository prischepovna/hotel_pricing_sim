from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import any_user, teacher_only
from app.core.db import get_db
from app.core.errors import conflict, not_found
from app.models import MarketEvent, RoomType, ScenarioEvent, SessionRoom
from app.schemas.domain import MarketEventIn, MarketEventOut, RoomTypeIn, RoomTypeOut

router = APIRouter(tags=["reference"])


def _commit_unique(db: Session, what: str) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise conflict("ALREADY_EXISTS", f"{what} с таким названием уже существует") from None


# ---- категории номеров
@router.get("/room-types", response_model=list[RoomTypeOut], dependencies=[Depends(any_user)])
def list_room_types(db: Session = Depends(get_db)):
    return db.scalars(select(RoomType).order_by(RoomType.name)).all()


@router.post("/room-types", response_model=RoomTypeOut, status_code=201, dependencies=[Depends(teacher_only)])
def create_room_type(data: RoomTypeIn, db: Session = Depends(get_db)):
    obj = RoomType(**data.model_dump())
    db.add(obj)
    _commit_unique(db, "Категория номеров")
    return obj


@router.put("/room-types/{item_id}", response_model=RoomTypeOut, dependencies=[Depends(teacher_only)])
def update_room_type(item_id: int, data: RoomTypeIn, db: Session = Depends(get_db)):
    obj = db.get(RoomType, item_id)
    if obj is None:
        raise not_found("Категория номеров")
    for k, v in data.model_dump().items():
        setattr(obj, k, v)
    _commit_unique(db, "Категория номеров")
    return obj


@router.delete("/room-types/{item_id}", status_code=204, dependencies=[Depends(teacher_only)])
def delete_room_type(item_id: int, db: Session = Depends(get_db)):
    obj = db.get(RoomType, item_id)
    if obj is None:
        raise not_found("Категория номеров")
    if db.scalar(select(SessionRoom.id).where(SessionRoom.room_type_id == item_id).limit(1)):
        raise conflict("REFERENCE_IN_USE", "Категория используется в сеансах учеников и не может быть удалена")
    db.delete(obj)
    db.commit()


# ---- рыночные события
@router.get("/market-events", response_model=list[MarketEventOut], dependencies=[Depends(any_user)])
def list_market_events(db: Session = Depends(get_db)):
    return db.scalars(select(MarketEvent).order_by(MarketEvent.name)).all()


@router.post("/market-events", response_model=MarketEventOut, status_code=201, dependencies=[Depends(teacher_only)])
def create_market_event(data: MarketEventIn, db: Session = Depends(get_db)):
    obj = MarketEvent(**data.model_dump())
    db.add(obj)
    _commit_unique(db, "Событие")
    return obj


@router.put("/market-events/{item_id}", response_model=MarketEventOut, dependencies=[Depends(teacher_only)])
def update_market_event(item_id: int, data: MarketEventIn, db: Session = Depends(get_db)):
    obj = db.get(MarketEvent, item_id)
    if obj is None:
        raise not_found("Событие")
    for k, v in data.model_dump().items():
        setattr(obj, k, v)
    _commit_unique(db, "Событие")
    return obj


@router.delete("/market-events/{item_id}", status_code=204, dependencies=[Depends(teacher_only)])
def delete_market_event(item_id: int, db: Session = Depends(get_db)):
    obj = db.get(MarketEvent, item_id)
    if obj is None:
        raise not_found("Событие")
    if db.scalar(select(ScenarioEvent.id).where(ScenarioEvent.event_id == item_id).limit(1)):
        raise conflict("REFERENCE_IN_USE", "Событие используется в сценариях и не может быть удалено")
    db.delete(obj)
    db.commit()
