import os

from django.apps import AppConfig


class Cfg(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.dosar'
    label = 'dosar'

    def ready(self):
        # Doar în procesul web de producție (gunicorn), nu la migrate/test/shell.
        import sys
        # Doar în procesul web gunicorn: comenzile scurte (manage.py ...) nu trebuie să „consume" rularea zilnică.
        if os.environ.get('DOSAR_SCHEDULER') == '1' and 'gunicorn' in os.path.basename(sys.argv[0]):
            from . import scheduler, worker
            scheduler.porneste()
            worker.porneste()
