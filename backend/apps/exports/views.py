from django.http import FileResponse, HttpResponse
from rest_framework.response import Response
from rest_framework.views import APIView
from django.conf import settings

from apps.common import IsAdminRole, iso, sid
from .models import Backup
from .services import create_backup, recipes_workbook, restore_backup

XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


class RecipesXlsxView(APIView):
    """Экспорт рецептов в настоящий XLSX. ?mine=1 — только свои."""
    def get(self, request):
        wb = recipes_workbook(request.user, only_mine=request.query_params.get('mine') == '1')
        resp = HttpResponse(content_type=XLSX)
        resp['Content-Disposition'] = 'attachment; filename="pureshque_recipes.xlsx"'
        wb.save(resp)
        return resp


def backup_dict(b):
    return {'id': sid(b.id), 'createdById': sid(b.created_by_id),
            'createdByName': b.created_by.first_name if b.created_by else 'Администратор',
            'filename': b.filename, 'sizeMb': b.size_mb, 'status': b.status, 'createdAt': iso(b.created_at)}


class BackupListView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return Response([backup_dict(b) for b in Backup.objects.select_related('created_by')])

    def post(self, request):
        return Response(backup_dict(create_backup(request.user)), status=201)


class BackupRestoreView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request, pk):
        b = Backup.objects.filter(pk=pk).first()
        if not b:
            return Response({'error': 'Копия не найдена'}, status=404)
        try:
            restore_backup(b)
        except FileNotFoundError as e:
            return Response({'error': str(e)}, status=404)
        return Response({'ok': True})


class BackupDownloadView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        b = Backup.objects.filter(pk=pk).first()
        path = settings.BACKUP_DIR / b.filename if b else None
        if not path or not path.exists():
            return Response({'error': 'Файл не найден'}, status=404)
        return FileResponse(open(path, 'rb'), as_attachment=True, filename=b.filename)
