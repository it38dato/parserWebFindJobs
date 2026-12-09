from django.contrib import admin
from django.urls import path
from findJobs.views import index, toggle_favorite, run_parser

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', index, name='index'),
    path('fav/<int:pk>/', toggle_favorite, name='toggle_favorite'),
    path('refresh/', run_parser, name='run_parser'),
]