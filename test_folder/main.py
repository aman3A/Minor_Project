from fastapi import FastAPI
import csv
import json
from datetime import datetime

app = FastAPI()


@app.get("/")
async def root():
    data = []

    with open("teaching_log.csv", "r", newline="", encoding="utf-8") as file:
        rows = list(csv.reader(file))

    # Clear consumed records so old data does not remain after each API read.
    with open("teaching_log.csv", "w", newline="", encoding="utf-8"):
        pass

    for row in rows:
        if len(row) < 6:
            continue

        teacher_id, name, date_str, start_str, end_str = row[:5]
        try:
            start_dt = datetime.strptime(f"{date_str} {start_str}", "%Y-%m-%d %H:%M:%S")
            end_dt = datetime.strptime(f"{date_str} {end_str}", "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue

        data_item = {
            "id": teacher_id,
            "name": name,
            "start_time": start_dt.isoformat(),
            "end_time": end_dt.isoformat(),
            "username": "mabi1234",
            "cctv_id": "s1",
        }
        data.append(data_item)

    return json.dumps(data, indent=2)