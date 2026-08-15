import cv2
import time
import csv
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional
import requests
import face_recognition
from ultralytics import YOLO
from teacher_info import fetch_teacher_images

# -------------------------------
# CONFIG
# -------------------------------
GRACE_PERIOD = 3          # seconds to wait before pausing timer
FACE_CHECK_INTERVAL = 10  # frames to skip face recognition
CSV_FILE = "teaching_log.csv"
YOLO_MODEL_PATH = "yolov8n.pt"
WINDOW_NAME = "Day 8 - Final System"

API_URL = "http://192.168.100.107:8000/api/teacher-info/"
API_PAYLOAD = {"username": "mabi1234", "cctv_id": "s3"}
DOWNLOAD_DIR = Path("downloaded_teacher_images")
CAMERA_INDEX = 0


def load_known_teacher_encodings():
    """Fetch teacher images via API and generate one face encoding per teacher image."""
    teacher_data = fetch_teacher_images(API_URL, API_PAYLOAD, DOWNLOAD_DIR, display_images=False)
    known_teachers = []
    known_teacher_encodings = []

    for item in teacher_data:
        image = face_recognition.load_image_file(item["path"])
        encodings = face_recognition.face_encodings(image)
        if not encodings:
            continue

        known_teachers.append({"teacher_id": item["teacher_id"], "name": item["name"]})
        known_teacher_encodings.append(encodings[0])

    if not known_teacher_encodings:
        raise RuntimeError("No valid teacher face encodings loaded from API images.")

    return known_teachers, known_teacher_encodings


def detect_faces(rgb_frame, frame_count):
    """Run face detection only every N frames to reduce CPU load."""
    if frame_count % FACE_CHECK_INTERVAL != 0:
        return [], []

    face_locations = face_recognition.face_locations(rgb_frame)
    face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
    return face_locations, face_encodings


def match_teacher_for_track(
    person_box,
    face_locations,
    face_encodings,
    known_teachers,
    known_teacher_encodings,
):
    """Return matched teacher profile when a face inside the track box matches known encodings."""

    x1, y1, x2, y2 = person_box
    for (top, right, bottom, left), face_enc in zip(face_locations, face_encodings):
        cx = (left + right) // 2
        cy = (top + bottom) // 2
        if not (x1 < cx < x2 and y1 < cy < y2):
            continue

        match = face_recognition.compare_faces(known_teacher_encodings, face_enc, tolerance=0.5)
        if not any(match):
            continue

        matched_index = match.index(True)
        return known_teachers[matched_index]

    return None


def _new_teacher_record() -> Dict[str, Optional[float]]:
    """Create a timing record for one teacher."""
    return {
        "teacher_name": "",
        "total_time": 0.0,
        "first_start_ts": None,
        "last_end_ts": None,
        "active_start_ts": None,
    }


def start_teacher_session(teacher_records, teacher_id, teacher_name, now):
    """Open a teaching session for a teacher if there is no active session."""
    record = teacher_records.setdefault(teacher_id, _new_teacher_record())
    record["teacher_name"] = teacher_name
    if record["active_start_ts"] is None:
        record["active_start_ts"] = now
        if record["first_start_ts"] is None:
            record["first_start_ts"] = now


def end_teacher_session(teacher_records, teacher_id, now):
    """Close the active session and accumulate elapsed seconds."""
    record = teacher_records.get(teacher_id)
    if not record or record["active_start_ts"] is None:
        return

    record["total_time"] += now - record["active_start_ts"]
    record["active_start_ts"] = None
    record["last_end_ts"] = now


def close_missing_tracks(track_to_teacher, last_seen_by_track, current_ids, now, teacher_records):
    """End sessions for tracks that have disappeared longer than grace period."""
    for track_id in list(track_to_teacher.keys()):
        if track_id in current_ids:
            continue

        last_seen = last_seen_by_track.get(track_id)
        if last_seen is None or now - last_seen <= GRACE_PERIOD:
            continue

        teacher_id = track_to_teacher.pop(track_id)
        end_teacher_session(teacher_records, teacher_id, now)
        last_seen_by_track.pop(track_id, None)


def finalize_open_sessions(track_to_teacher, teacher_records, now):
    """Close all active sessions when program exits."""
    for teacher_id in set(track_to_teacher.values()):
        end_teacher_session(teacher_records, teacher_id, now)


def save_teaching_log_and_sync(csv_file, teacher_records, payload):
    """Append one row per teacher, then explicitly push the data to Django."""
    file_exists = Path(csv_file).exists()
    needs_header = (not file_exists) or Path(csv_file).stat().st_size == 0

    to_sync = []
    with open(csv_file, "a", newline="") as f:
        writer = csv.writer(f)
        if needs_header:
            writer.writerow(["teacher_id", "name", "date", "start_time", "end_time", "total_seconds"])

        for teacher_id, record in teacher_records.items():
            total_seconds = int(record["total_time"] or 0)
            if total_seconds <= 0:
                continue

            start_ts = record["first_start_ts"]
            end_ts = record["last_end_ts"]
            if start_ts is None:
                continue

            start_dt = datetime.fromtimestamp(start_ts)
            end_dt = datetime.fromtimestamp(end_ts) if end_ts is not None else start_dt

            writer.writerow([
                teacher_id,
                record["teacher_name"],
                start_dt.strftime("%Y-%m-%d"),
                start_dt.strftime("%H:%M:%S"),
                end_dt.strftime("%H:%M:%S"),
                total_seconds,
            ])
            
            to_sync.append({
                "id": teacher_id,
                "name": record["teacher_name"],
                "start_time": start_dt.isoformat(),
                "end_time": end_dt.isoformat(),
                "username": payload.get("username"),
                "cctv_id": payload.get("cctv_id"),
            })

    if not to_sync:
        print("No valid records to sync.")
        return

    push_url = "http://192.168.100.107:8000/api/teacher-info/data-ready/"
    try:
        push_payload = {
            "status": "data_ready",
            "rows_written": len(to_sync),
            "data": to_sync,  # Data directly appended here!
        }
        res = requests.post(push_url, json=push_payload, timeout=10)
        res.raise_for_status()
        print("Direct push successful:", res.json())
    except Exception as e:
        print("Failed to push data directly:", e)


def main():
    """Run teacher tracking + face matching loop and persist per-teacher teaching time."""
    model = YOLO(YOLO_MODEL_PATH)
    known_teachers, known_teacher_encodings = load_known_teacher_encodings()
    known_teachers_by_id = {item["teacher_id"]: item["name"] for item in known_teachers}

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        raise RuntimeError(f"Unable to open camera index {CAMERA_INDEX}.")

    track_to_teacher = {}
    last_seen_by_track = {}
    teacher_records = {}
    frame_count = 0
    prev_time = time.time()

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        frame_count += 1
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = model.track(frame, persist=True, conf=0.5, verbose=False)
        current_ids = []

        face_locations, face_encodings = detect_faces(rgb_frame, frame_count)

        if results[0].boxes is not None:
            for box in results[0].boxes:
                if int(box.cls[0]) != 0 or box.id is None:
                    continue

                track_id = int(box.id[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                person_box = (x1, y1, x2, y2)
                current_ids.append(track_id)

                if track_id not in track_to_teacher:
                    matched_teacher = match_teacher_for_track(
                        person_box,
                        face_locations,
                        face_encodings,
                        known_teachers,
                        known_teacher_encodings,
                    )
                    if matched_teacher:
                        teacher_id = matched_teacher["teacher_id"]
                        teacher_name = matched_teacher["name"]
                        track_to_teacher[track_id] = teacher_id
                        start_teacher_session(teacher_records, teacher_id, teacher_name, time.time())

                color = (255, 0, 0)
                label = f"ID: {track_id}"
                if track_id in track_to_teacher:
                    teacher_id = track_to_teacher[track_id]
                    teacher_name = known_teachers_by_id.get(teacher_id, "Unknown")
                    color = (0, 255, 0)
                    label = f"TEACHER: {teacher_name} ({teacher_id})"
                    last_seen_by_track[track_id] = time.time()

                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        now = time.time()
        close_missing_tracks(track_to_teacher, last_seen_by_track, current_ids, now, teacher_records)

        fps = 1 / (now - prev_time)
        prev_time = now

        display_time = 0.0
        for record in teacher_records.values():
            elapsed = record["total_time"] or 0.0
            active_start = record["active_start_ts"]
            if active_start is not None:
                elapsed += now - active_start
            display_time += elapsed

        cv2.putText(
            frame,
            f"Teaching Time: {int(display_time)} sec",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2,
        )
        cv2.putText(
            frame,
            f"FPS: {int(fps)}",
            (20, 80),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (255, 255, 0),
            2,
        )

        cv2.imshow(WINDOW_NAME, frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    finalize_open_sessions(track_to_teacher, teacher_records, time.time())

    save_teaching_log_and_sync(CSV_FILE, teacher_records, API_PAYLOAD)

    cap.release()
    cv2.destroyAllWindows()

    grand_total = int(sum((r["total_time"] or 0.0) for r in teacher_records.values()))
    print("Teaching time saved to", CSV_FILE)
    print(f"Total Teaching Time (all teachers): {grand_total} sec")
    for teacher_id, record in teacher_records.items():
        print(f"{record['teacher_name']} ({teacher_id}): {int(record['total_time'] or 0.0)} sec")


if __name__ == "__main__":
    main()
