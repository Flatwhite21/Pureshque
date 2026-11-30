from celery import shared_task


@shared_task
def backup_database_task():
    from .services import create_backup
    return create_backup().filename
