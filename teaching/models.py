from django.db import models
from minor_app.models import Teacher, Class, Subject

class TeachingRecord(models.Model):
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    grade = models.ForeignKey(Class, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    entry_time = models.DateTimeField()
    exit_time = models.DateTimeField()
    total_teaching_time = models.DurationField(blank=True, null=True)

    class Meta:
        unique_together = ("teacher", "grade", "subject", "entry_time", "exit_time")


    def save(self, *args, **kwargs):
        if self.entry_time and self.exit_time:
            self.total_teaching_time = self.exit_time - self.entry_time
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.teacher} - {self.grade} - {self.subject}"

    