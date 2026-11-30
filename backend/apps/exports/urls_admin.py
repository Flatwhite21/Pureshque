from django.urls import include, path
from .views import BackupDownloadView, BackupListView, BackupRestoreView

urlpatterns = [
    path('', include('apps.users.urls_admin')),
    path('backups/', BackupListView.as_view()),
    path('backups/<int:pk>/restore/', BackupRestoreView.as_view()),
    path('backups/<int:pk>/download/', BackupDownloadView.as_view()),
]
