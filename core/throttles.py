"""
Custom DRF throttle classes for the Pinry API.

Throttle scopes are configured in Django settings under
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']. Override any rate by
changing the corresponding setting value.

Rate limiting uses Django's cache framework.  When the limit is
exceeded DRF automatically returns HTTP 429 with a Retry-After
header, so no extra middleware wiring is required.
"""

from rest_framework.throttling import SimpleRateThrottle


class _ScopedRateThrottle(SimpleRateThrottle):
    """
    Base class that resolves the user identity and delegates to a
    named scope.  Sub-classes set ``scope`` and optionally override
    ``allow_request`` to gate on HTTP method.
    """

    def get_cache_key(self, request, view):
        if request.user and request.user.is_authenticated:
            ident = request.user.pk
        else:
            ident = self.get_ident(request)
        return self.cache_format % {
            'scope': self.scope,
            'ident': ident,
        }


# ---------------------------------------------------------------------------
# Read endpoints  (GET / HEAD / OPTIONS)
# ---------------------------------------------------------------------------

class AnonReadRateThrottle(_ScopedRateThrottle):
    """Throttle anonymous read requests.  Scope: ``anon_read``."""

    scope = 'anon_read'

    def allow_request(self, request, view):
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            return True
        if request.user and request.user.is_authenticated:
            return True
        return super().allow_request(request, view)


class UserReadRateThrottle(_ScopedRateThrottle):
    """Throttle authenticated read requests.  Scope: ``user_read``."""

    scope = 'user_read'

    def allow_request(self, request, view):
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            return True
        if not (request.user and request.user.is_authenticated):
            return True
        return super().allow_request(request, view)


# ---------------------------------------------------------------------------
# Write endpoints  (POST / PUT / PATCH / DELETE)
# ---------------------------------------------------------------------------

class AnonWriteRateThrottle(_ScopedRateThrottle):
    """Throttle anonymous write requests.  Scope: ``anon_write``."""

    scope = 'anon_write'

    def allow_request(self, request, view):
        if request.method in ('GET', 'HEAD', 'OPTIONS'):
            return True
        if request.user and request.user.is_authenticated:
            return True
        return super().allow_request(request, view)


class UserWriteRateThrottle(_ScopedRateThrottle):
    """Throttle authenticated write requests.  Scope: ``user_write``."""

    scope = 'user_write'

    def allow_request(self, request, view):
        if request.method in ('GET', 'HEAD', 'OPTIONS'):
            return True
        if not (request.user and request.user.is_authenticated):
            return True
        return super().allow_request(request, view)


# ---------------------------------------------------------------------------
# Image upload  (POST only, authenticated)
# ---------------------------------------------------------------------------

class UploadRateThrottle(_ScopedRateThrottle):
    """
    Throttle image-upload requests.  Scope: ``upload``.

    Applied only to POST; all other methods pass through.
    """

    scope = 'upload'

    def allow_request(self, request, view):
        if request.method != 'POST':
            return True
        return super().allow_request(request, view)


# ---------------------------------------------------------------------------
# Authentication / registration  (login, signup)
# ---------------------------------------------------------------------------

class LoginRateThrottle(_ScopedRateThrottle):
    """
    Throttle login and registration requests.  Scope: ``login``.

    Intentionally aggressive to mitigate brute-force attacks.
    """

    scope = 'login'

    def allow_request(self, request, view):
        if request.method not in ('POST',):
            return True
        return super().allow_request(request, view)
