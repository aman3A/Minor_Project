
from rest_framework import serializers
from .models import TeachingRecord
from minor_app.models import Class, Teacher, Subject
from account.models import School_Profile

class TeachingRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeachingRecord
        fields = '__all__'  

class TeacherInfoSend(serializers.ModelSerializer):
    class Meta:
        model = Teacher
        fields = ['id','name','img']