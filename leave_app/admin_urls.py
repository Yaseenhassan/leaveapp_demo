from django.urls import path
from .admin import college_admin_site

urlpatterns = [
    path('', college_admin_site.urls),
]