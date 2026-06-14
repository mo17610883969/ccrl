try:
    import django
    print("django", django.__version__)
except ImportError:
    print("django NOT installed")

try:
    import pytest
    print("pytest", pytest.__version__)
except ImportError:
    print("pytest NOT installed")

try:
    import decouple
    print("decouple OK")
except ImportError:
    print("decouple NOT installed")
