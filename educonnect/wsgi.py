"""
WSGI config for educonnect project.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'educonnect.settings')

application = get_wsgi_application()


