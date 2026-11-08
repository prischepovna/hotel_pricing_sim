import io

import pandas as pd
from sqlalchemy import func, select

from app.models import Dataset, HistoricalBooking
from tests.conftest import API


def csv_bytes(rows: list[dict]) -> bytes:
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8")


def good_rows(n=5):
    return [
        {"arrival_date": f"2026-07-{i + 1:02d}", "lead_time": 10 + i, "price": 100 + i, "stay_length": 2,
         "is_canceled": i % 2}
        for i in range(n)
    ]


def upload(client, headers, content: bytes, name="набор", filename="data.csv"):
    return client.post(f"{API}/datasets/import", headers=headers, data={"name": name},
                       files={"file": (filename, content, "text/csv")})


def test_valid_csv_is_imported(client, auth, db):
    r = upload(client, auth("analyst"), csv_bytes(good_rows(5)))
    assert r.status_code == 201, r.text
    ds = r.json()
    assert ds["status"] == "validated" and ds["row_count"] == 5
    assert db.scalar(select(func.count(HistoricalBooking.id))) == 5
    stats = client.get(f"{API}/datasets/{ds['id']}/stats", headers=auth("analyst")).json()
    assert stats["rows"] == 5 and stats["cancel_rate"] == 0.4 and stats["by_month"][0]["month"] == 7


def test_hotel_booking_demand_format_is_supported(client, auth):
    rows = [
        {"arrival_date_year": 2016, "arrival_date_month": "July", "arrival_date_day_of_month": d, "lead_time": 30,
         "adr": 95.5, "stays_in_weekend_nights": 1, "stays_in_week_nights": 2, "is_canceled": 0}
        for d in range(1, 4)
    ]
    r = upload(client, auth("analyst"), csv_bytes(rows))
    assert r.status_code == 201, r.text
    assert r.json()["row_count"] == 3


def test_xlsx_is_supported(client, auth):
    buf = io.BytesIO()
    pd.DataFrame(good_rows(3)).to_excel(buf, index=False)
    r = client.post(f"{API}/datasets/import", headers=auth("analyst"), data={"name": "xlsx"},
                    files={"file": ("d.xlsx", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 201 and r.json()["row_count"] == 3


def test_invalid_rows_reject_whole_file_with_row_report(client, auth, db):
    rows = good_rows(5)
    rows[1]["price"] = -5
    rows[3]["stay_length"] = 0
    rows[4]["arrival_date"] = "not-a-date"
    r = upload(client, auth("analyst"), csv_bytes(rows))
    assert r.status_code == 422 and r.json()["code"] == "DATASET_INVALID"
    errors = r.json()["details"]
    assert {(e["row"], e["column"]) for e in errors} == {(3, "price"), (5, "stay_length"), (6, "checkin_date")}
    # частичного сохранения нет: брони не записаны, остаётся запись об отклонённом наборе
    assert db.scalar(select(func.count(HistoricalBooking.id))) == 0
    rejected = db.scalar(select(Dataset))
    assert rejected.status == "rejected" and rejected.row_count == 0 and rejected.error_report


def test_missing_columns_and_wrong_type_and_empty(client, auth):
    h = auth("analyst")
    r = upload(client, h, csv_bytes([{"foo": 1, "bar": 2}]))
    assert r.status_code == 422 and r.json()["code"] == "MISSING_COLUMNS"
    assert upload(client, h, b"x", filename="data.txt").status_code == 415
    assert upload(client, h, b"arrival_date,lead_time\n").status_code == 422


def test_only_analyst_can_import(client, auth):
    for who in ("student", "teacher"):
        assert upload(client, auth(who), csv_bytes(good_rows())).status_code == 403
