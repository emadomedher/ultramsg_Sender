from django.contrib import admin
from django.urls import path, include

from apps.whatsapp.views import HomePageView

urlpatterns = [
    path("", HomePageView.as_view(), name="home"),
    path("admin/", admin.site.urls),
    path("send/", include("apps.whatsapp.urls", namespace="whatsapp")),
]
