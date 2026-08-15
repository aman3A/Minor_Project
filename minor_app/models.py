from django.db import models
from account.models import School_Profile
from django.utils.html import format_html
from django.utils.text import slugify  # Added for slug generation

class Class(models.Model):
    id = models.AutoField(primary_key=True)
    school = models.ForeignKey(School_Profile, on_delete=models.CASCADE, related_name='classes')
    name = models.CharField(max_length=100, null=False)
    cctv = models.CharField(max_length=100, null=False, unique=True)

    def __str__(self):
        return self.name

class Teacher(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, null=False)
    img = models.ImageField(upload_to='Teacher_image/', null=True, blank=True)
    url = models.SlugField(max_length=100, unique=True, blank=True) 
    phone = models.CharField(max_length=25, null=True, blank=True)
    email = models.EmailField()
    address = models.TextField(null=True, blank=True)
    whatsapp = models.TextField(null=True, blank=True)
    facebook = models.TextField(null=True, blank=True)
    linkedin = models.TextField(null=True, blank=True)
    school = models.ForeignKey(School_Profile, on_delete=models.CASCADE, related_name='teachers')

    def save(self, *args, **kwargs):
        if not self.url:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Teacher.objects.filter(url=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.url = slug
        super().save(*args, **kwargs)

    def img_tag(self):
        if self.img and self.img.url:
            return format_html('<img src="{}" style="width: 50px; height: 50px; border-radius: 50%;" />', self.img.url)
        else:
            return format_html('<div style="width: 50px; height: 50px; border-radius: 50%; background-color: #ddd; display: flex; align-items: center; justify-content: center;"><i class="bi bi-person-fill" style="color: #666;"></i></div>')

    def __str__(self):
        return self.name


class Subject(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=100, null=False, blank=False)
    credit_hour = models.SmallIntegerField(default=1)
    Teacher = models.ForeignKey(Teacher, on_delete=models.SET_NULL, null=True, blank=True)
    grade = models.ForeignKey(Class, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['name', 'grade', 'Teacher'], name='unique_subject_per_teacher_grade'),
            models.UniqueConstraint(fields=['Teacher', 'grade'], name='unique_teacher_per_grade'),
        ]

    def __str__(self):
        return self.name
