from django.db import models
from django.contrib.auth.models import User

# Create your models here.
class School_Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=300, null=False)
    address = models.CharField(max_length=500, null=False)

    def __str__(self):
        return f"{self.user.username}-{self.name}"

