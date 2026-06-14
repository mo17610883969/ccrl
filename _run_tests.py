import sys
import subprocess

# Install dependencies
subprocess.check_call([
    sys.executable, "-m", "pip", "install",
    "django", "pytest-django", "python-dateutil", "python-decouple",
    "fakeredis[lua]", "django-redis", "django-model-utils",
    "django-simple-history", "django-widget-tweaks", "django-select2",
    "django-debug-toolbar", "django-allauth[socialaccount]",
    "django-celery-beat", "django-celery-results",
    "django-health-check[celery,redis]",
    "beautifulsoup4", "requests", "requests-ratelimiter",
    "pillow", "unidecode", "defusedxml", "icalendar",
    "aiohttp", "apprise", "celery", "croniter",
    "tblib", "coverage",
])

# Run tests
import os
os.environ["PYTHONPATH"] = "src"
os.environ["DJANGO_SETTINGS_MODULE"] = "config.test_settings"

sys.path.insert(0, "src")

import pytest
sys.exit(pytest.main([
    "src/app/tests/test_statistics.py",
    "-v",
]))
