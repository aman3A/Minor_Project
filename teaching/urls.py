from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import DataReadyAckView, TeacherInfoView, TeachingRecordViewSet, get_api_data

router = DefaultRouter()
router.register(r'teaching-records', TeachingRecordViewSet)

urlpatterns = [
    path('', include(router.urls)),
    path('teacher-info/', TeacherInfoView.as_view(), name='teacher-info'),
    path('teacher-info/data-ready/', DataReadyAckView.as_view(), name='teacher-info-data-ready'),
    path('get-api-data/', get_api_data, name='get-api-data'),
]