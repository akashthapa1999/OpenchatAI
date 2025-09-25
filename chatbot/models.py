
# Create your models here.
from django.db import models

class Project(models.Model):
    """
    Simple model to store a 'loaded' project path and when it was loaded.
    """
    path = models.CharField(max_length=1024)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.path} ({self.created_at:%Y-%m-%d %H:%M:%S})"
