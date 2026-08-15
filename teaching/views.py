# your_app_name/views.py
import json
from datetime import datetime

import requests
from django.contrib.auth.models import User
from django.http import JsonResponse
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from account.models import School_Profile
from minor_app.models import Class, Subject, Teacher
from .models import TeachingRecord
from .serializers import TeacherInfoSend, TeachingRecordSerializer




class TeachingRecordViewSet(viewsets.ModelViewSet):
    queryset = TeachingRecord.objects.all()
    serializer_class = TeachingRecordSerializer


def _process_teaching_records(data):
    created_records = []
    skipped_count = 0
    errors = []

    for item in data:
        try:
            teacher_id = item.get("id") or item.get("teacher_id")
            teacher = Teacher.objects.get(id=teacher_id)

            classroom = None
            username = item.get("username")
            cctv_id = item.get("cctv_id")
            if username and cctv_id:
                try:
                    user = User.objects.get(username=username)
                    school = School_Profile.objects.get(user=user)
                    classroom = Class.objects.get(cctv=cctv_id, school=school)
                except (User.DoesNotExist, School_Profile.DoesNotExist, Class.DoesNotExist):
                    classroom = None

            if classroom is None:
                grade_name = item.get("grade")
                if grade_name:
                    classroom = Class.objects.get(name=grade_name)

            if classroom is None:
                raise ValueError("Classroom could not be resolved from payload")

            subject = None
            subject_name = item.get("subject")
            if subject_name:
                subject = Subject.objects.filter(name=subject_name, grade=classroom).first()

            if subject is None:
                subject = Subject.objects.filter(grade=classroom, Teacher=teacher).first()

            if subject is None:
                subject = Subject.objects.filter(grade=classroom).first()

            if subject is None:
                raise ValueError("Subject could not be resolved for classroom")

            entry_time = datetime.fromisoformat(item["start_time"])
            exit_time = datetime.fromisoformat(item["end_time"])

            record, created = TeachingRecord.objects.get_or_create(
                teacher=teacher,
                grade=classroom,
                subject=subject,
                entry_time=entry_time,
                exit_time=exit_time,
                defaults={"total_teaching_time": exit_time - entry_time},
            )
            if created:
                created_records.append(str(record))
        except Exception as exc:
            # Keep processing remaining items if one record fails.
            skipped_count += 1
            if len(errors) < 20:
                errors.append({"item": item, "error": str(exc)})

    return {
        "fetched": len(data),
        "created_records": created_records,
        "created_count": len(created_records),
        "skipped_count": skipped_count,
        "errors": errors,
    }


def _normalize_external_payload(data):
    if isinstance(data, list):
        return data

    # Some clients return JSON as a string body, e.g. json.dumps([...]).
    if isinstance(data, str):
        parsed = json.loads(data)
        if isinstance(parsed, list):
            return parsed

    raise ValueError("Expected list payload from external API")


def _fetch_and_process_records(url):
    response = requests.get(url, timeout=5)
    if response.status_code != 200:
        raise requests.RequestException(f"Failed to fetch data: {response.status_code}")

    data = _normalize_external_payload(response.json())

    return _process_teaching_records(data)


class TeacherInfoView(APIView):
    def post(self, request):
        username = request.data.get("username")
        cctv_id = request.data.get("cctv_id")

        if not username or not cctv_id:
            return Response(
                {"error": "username and cctv_id are required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.get(username=username)
            school = School_Profile.objects.get(user=user)
            classroom = Class.objects.get(cctv=cctv_id, school=school)
            subjects = Subject.objects.filter(grade=classroom).select_related("Teacher")
            teachers = [sub.Teacher for sub in subjects if sub.Teacher is not None]
            serializer = TeacherInfoSend(teachers, many=True)
            # Keep legacy response format (list) for existing laptop client.
            return Response(serializer.data, status=status.HTTP_200_OK)

        except User.DoesNotExist:
            return Response({"error": "User not found"}, status=status.HTTP_404_NOT_FOUND)
        except School_Profile.DoesNotExist:
            return Response({"error": "School profile not found"}, status=status.HTTP_404_NOT_FOUND)
        except Class.DoesNotExist:
            return Response({"error": "Class not found"}, status=status.HTTP_404_NOT_FOUND)


class DataReadyAckView(APIView):
    def post(self, request):
        direct_data = request.data.get("data")
        source_url = request.data.get("source_url")
        if not source_url:
            # Fallback: pull from the same host that sent this ACK.
            remote_addr = request.META.get("REMOTE_ADDR", "127.0.0.1")
            source_url = f"http://{remote_addr}:8000/"
        sync_now = request.data.get("sync_now", True)

        sync = {
            "ack": False,
            "message": "sync skipped",
            "summary": None,
        }

        if direct_data and isinstance(direct_data, list):
            try:
                summary = _process_teaching_records(direct_data)
                sync = {
                    "ack": True,
                    "message": "teaching records synced from payload",
                    "summary": summary,
                }
            except Exception as exc:
                sync = {
                    "ack": False,
                    "message": "push sync failed",
                    "error": str(exc),
                    "summary": None,
                }
        elif sync_now:
            try:
                summary = _fetch_and_process_records(source_url)
                sync = {
                    "ack": True,
                    "message": "teaching records synced",
                    "summary": summary,
                }
            except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
                sync = {
                    "ack": False,
                    "message": "data-ready received but sync failed",
                    "error": str(exc),
                    "summary": None,
                }

        return Response(
            {
                "ack": True,
                "message": "Data-ready acknowledgement received",
                "rows_written": request.data.get("rows_written", 0),
                "username": request.data.get("username"),
                "cctv_id": request.data.get("cctv_id"),
                "source_url_used": source_url,
                "sync": sync,
            },
            status=status.HTTP_200_OK,
        )


def get_api_data(request):
    url = request.GET.get("source_url", "http://192.168.100.145:8000/")
    try:
        summary = _fetch_and_process_records(url)
        return JsonResponse({"ack": True, **summary})
    except (requests.RequestException, ValueError, json.JSONDecodeError) as exc:
        return JsonResponse({"ack": False, "error": str(exc)}, status=500)