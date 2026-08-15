from django.contrib import admin
from .models import Class, Teacher, Subject

# Configure admin site
admin.site.site_header = "School Monitoring System Administration"
admin.site.site_title = "School Monitoring Admin"
admin.site.index_title = "Welcome to School Monitoring System Admin Panel"

# configure the admin interface for the School, Class, Teacher, and TeachingSession models
class ClassAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'school', 'cctv')
    list_display_links = ('id', 'name')
    search_fields = ('name', 'cctv')
    list_filter = ('school',)
    ordering = ('name',)
    readonly_fields = ('id',)
    list_per_page = 25

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'cctv'),
            'classes': ('wide',),
        }),
        ('Relationships', {
            'fields': ('school',),
            'classes': ('collapse',),
        }),
    )

class TeacherAdmin(admin.ModelAdmin):
    list_display = ('id', 'img_tag', 'name', 'email', 'phone', 'school')
    list_display_links = ('id', 'img_tag', 'name')
    search_fields = ('name', 'email', 'phone', 'address')
    list_filter = ('school',)
    ordering = ('name',)
    readonly_fields = ('id', 'url', 'img_tag')
    list_per_page = 25

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'email', 'phone', 'address'),
            'classes': ('wide',),
        }),
        ('Profile Image', {
            'fields': ('img', 'img_tag'),
            'classes': ('collapse',),
        }),
        ('Social Links', {
            'fields': ('whatsapp', 'facebook', 'linkedin'),
            'classes': ('collapse',),
        }),
        ('Relationships', {
            'fields': ('school',),
            'classes': ('collapse',),
        }),
    )

class SubjectAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'credit_hour', 'Teacher', 'grade')
    list_display_links = ('id', 'name')
    search_fields = ('name', 'Teacher__name', 'grade__name')
    list_filter = ('grade', 'Teacher')
    ordering = ('name',)
    readonly_fields = ('id',)
    list_per_page = 25

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'credit_hour'),
            'classes': ('wide',),
        }),
        ('Relationships', {
            'fields': ('Teacher', 'grade'),
            'classes': ('collapse',),
        }),
    )

# Register your models here.
admin.site.register(Class, ClassAdmin)
admin.site.register(Teacher, TeacherAdmin)
admin.site.register(Subject, SubjectAdmin)

