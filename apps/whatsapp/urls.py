from django.urls import path
from .views import UploadAndSendView

app_name = "whatsapp"

urlpatterns = [
    path("", UploadAndSendView.as_view(), name="upload"),
]
