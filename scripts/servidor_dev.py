"""Servidor de desarrollo local (SQLite, DEBUG=1). Solo para desarrollo, nunca en producción.

    venv/Scripts/python scripts/servidor_dev.py [puerto]
"""
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)
os.environ.setdefault("DJANGO_DEBUG", "1")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.core.management import execute_from_command_line  # noqa: E402

puerto = sys.argv[1] if len(sys.argv) > 1 else "8001"
execute_from_command_line(["manage.py", "runserver", f"127.0.0.1:{puerto}", "--noreload"])
