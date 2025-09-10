from django.urls import path
from . import views

app_name = 'cleaner'

urlpatterns = [
    path('', views.index, name='index'),
    path('upload/', views.upload_dataset, name='upload_dataset'),
    path('overview/', views.overview, name='overview'),
    path('check_missing/', views.check_missing, name='check_missing'),
    path('duplicates/', views.duplicates, name='duplicates'),
    path('outliers/', views.outliers, name='outliers'),
    path('cleaned_overview/', views.cleaned_overview, name='cleaned_overview'),
    path('download_cleaned/', views.download_cleaned, name='download_cleaned'),
]

