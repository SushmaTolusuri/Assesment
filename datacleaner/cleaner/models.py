from django.db import models

# Create your models here.
from django.db import models

FILE_TYPE_CHOICES = (
    ('.csv', 'CSV'),
    ('.json', 'JSON'),
    ('.xlsx', 'XLSX'),
)

class Dataset(models.Model):
    name = models.CharField(max_length=255)
    file = models.FileField(upload_to='datasets/')
    data = models.TextField(blank=True, null=True)  # JSON representation (using orient='split')
    file_type = models.CharField(max_length=10, choices=FILE_TYPE_CHOICES)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
