"""Identity provider protocols and implementations.

Defines the interface for authentication/identity providers,
with a demo mode implementation for local development.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class IdentityProvider(Protocol):
    """Protocol for identity providers.

    Production implementations would integrate with OIDC/OAuth2/SSO.
    The DevIdentityProvider uses demo headers for local development.
    """

    def get_actor_id(self, headers: dict[str, str]) -> str:
        """Extract actor ID from request headers."""
        ...

    def get_roles(self, headers: dict[str, str]) -> tuple[str, ...]:
        """Extract roles from request headers."""
        ...

    def get_organization_id(self, headers: dict[str, str]) -> str:
        """Extract organization ID from request context."""
        ...

    def get_facility_id(self, headers: dict[str, str]) -> str:
        """Extract facility ID from request context."""
        ...

    def is_authenticated(self, headers: dict[str, str]) -> bool:
        """Check if the request is authenticated."""
        ...

    @property
    def provider_type(self) -> str:
        """Return the provider type identifier."""
        ...


class DevIdentityProvider:
    """Development/demo identity provider.

    Uses X-Demo-Actor-* headers for local development.
    Must NOT be used in production environments.
    """

    def __init__(
        self,
        default_actor_id: str = "demo-clinician-001",
        default_org_id: str = "org-demo",
        default_facility_id: str = "fac-demo",
        default_roles: tuple[str, ...] = ("nurse", "clinician"),
    ) -> None:
        self._default_actor_id = default_actor_id
        self._default_org_id = default_org_id
        self._default_facility_id = default_facility_id
        self._default_roles = default_roles

    def get_actor_id(self, headers: dict[str, str]) -> str:
        return headers.get("x-demo-actor-id", self._default_actor_id)

    def get_roles(self, headers: dict[str, str]) -> tuple[str, ...]:
        roles_str = headers.get("x-demo-actor-roles", "")
        if roles_str:
            return tuple(r.strip() for r in roles_str.split(",") if r.strip())
        return self._default_roles

    def get_organization_id(self, headers: dict[str, str]) -> str:
        return headers.get("x-demo-org-id", self._default_org_id)

    def get_facility_id(self, headers: dict[str, str]) -> str:
        return headers.get("x-demo-facility-id", self._default_facility_id)

    def is_authenticated(self, headers: dict[str, str]) -> bool:
        """Demo mode is always authenticated."""
        return True

    @property
    def provider_type(self) -> str:
        return "dev"


class ProductionIdentityProvider:
    """Production identity provider stub.

    Returns 401 for all requests until a real OIDC/OAuth2 provider is integrated.
    This ensures production environments require proper authentication.
    """

    def get_actor_id(self, headers: dict[str, str]) -> str:
        raise AuthenticationRequiredError("Production authentication not yet configured")

    def get_roles(self, headers: dict[str, str]) -> tuple[str, ...]:
        raise AuthenticationRequiredError("Production authentication not yet configured")

    def get_organization_id(self, headers: dict[str, str]) -> str:
        raise AuthenticationRequiredError("Production authentication not yet configured")

    def get_facility_id(self, headers: dict[str, str]) -> str:
        raise AuthenticationRequiredError("Production authentication not yet configured")

    def is_authenticated(self, headers: dict[str, str]) -> bool:
        return False

    @property
    def provider_type(self) -> str:
        return "production"


class AuthenticationRequiredError(Exception):
    """Raised when authentication is required but not available."""

    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(message)


def create_identity_provider() -> IdentityProvider:
    """Create the appropriate identity provider based on environment.

    Returns DevIdentityProvider in demo mode, ProductionIdentityProvider otherwise.
    """
    import os

    demo_mode = os.environ.get("CCALERT_DEMO_MODE", "").lower()
    if demo_mode in ("true", "1", "yes"):
        return DevIdentityProvider()
    return ProductionIdentityProvider()
