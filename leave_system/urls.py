from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Default admin (keep as backup)
    path('admin/', admin.site.urls),
    
    # Custom college admin (professional version)
    path('college-admin/', include('leave_app.admin_urls')),
    
    # Main app URLs
    path('', include('leave_app.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)