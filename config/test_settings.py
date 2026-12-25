# Isolated test/fixture-export settings. The normal application always uses MySQL.
from .settings import *
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": os.environ.get("PROSTUTI_TEST_DB", ":memory:")}}
