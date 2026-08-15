from django.urls import path
from .views import *

app_name = 'minor_app'

urlpatterns = [
    path('', home, name='home'),
    path('school/', school, name='school'),
    path('school/<int:school_id>/', school, name='school_detail'),
    path('admin_panel/<int:id>/', admin_panel, name='admin_panel'),
    path('create_class/', create_class, name='create_class'),
    path('delete_class/<str:class_name>/', delete_class, name='delete_class'),
    path('delete_teacher/<int:teacher_id>/', delete_teacher, name='delete_teacher'),
    path('edit_class/<int:class_id>/', edit_class, name='edit_class'),
    path('edit_teacher/<int:teacher_id>/', edit_teacher, name='edit_teacher'),
    path('create_teacher/', create_teacher, name='create_teacher'),
    path('create_subject/', create_subject, name='create_subject'),
    path('edit_subject/<int:subject_id>/', edit_subject, name='edit_subject'),
    path('delete_subject/<int:subject_id>/', delete_subject, name='delete_subject'),
]
