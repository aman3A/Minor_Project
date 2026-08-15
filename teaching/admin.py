from django.contrib import admin
from .models import TeachingRecord

@admin.register(TeachingRecord)
class TeachingRecordAdmin(admin.ModelAdmin):
    list_display = ('id', 'teacher', 'grade', 'subject', 'entry_time', 'exit_time', 'total_teaching_time')
    list_filter = ('teacher', 'grade', 'subject', 'entry_time')
    search_fields = ('teacher__name', 'grade__name', 'subject__name')
    date_hierarchy = 'entry_time'
    readonly_fields = ('total_teaching_time',)
