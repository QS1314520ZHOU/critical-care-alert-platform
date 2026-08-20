"""Tests for identity provider and tenant context.

Verifies:
- DevIdentityProvider extracts identity from demo headers
- ProductionIdentityProvider rejects unauthenticated requests
- TenantContext enforces organization scope
- create_identity_provider selects correct provider based on environment
- Cross-org isolation via TenantContext
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from ccalert.domain.identity_provider import (
    AuthenticationRequiredError,
    DevIdentityProvider,
    ProductionIdentityProvider,
    create_identity_provider,
)
from ccalert.domain.tenant_context import TenantContext

# ---------------------------------------------------------------------------
# DevIdentityProvider
# ---------------------------------------------------------------------------


class TestDevIdentityProvider:
    """Verify DevIdentityProvider extracts identity from demo headers."""

    def test_default_actor_id(self):
        provider = DevIdentityProvider()
        assert provider.get_actor_id({}) == "demo-clinician-001"

    def test_custom_actor_id(self):
        provider = DevIdentityProvider()
        assert provider.get_actor_id({"x-demo-actor-id": "custom-actor"}) == "custom-actor"

    def test_default_roles(self):
        provider = DevIdentityProvider()
        assert provider.get_roles({}) == ("nurse", "clinician")

    def test_custom_roles(self):
        provider = DevIdentityProvider()
        assert provider.get_roles({"x-demo-actor-roles": "doctor,pharmacist"}) == ("doctor", "pharmacist")

    def test_default_org_id(self):
        provider = DevIdentityProvider()
        assert provider.get_organization_id({}) == "org-demo"

    def test_custom_org_id(self):
        provider = DevIdentityProvider()
        assert provider.get_organization_id({"x-demo-org-id": "org-custom"}) == "org-custom"

    def test_default_facility_id(self):
        provider = DevIdentityProvider()
        assert provider.get_facility_id({}) == "fac-demo"

    def test_custom_facility_id(self):
        provider = DevIdentityProvider()
        assert provider.get_facility_id({"x-demo-facility-id": "fac-custom"}) == "fac-custom"

    def test_is_authenticated(self):
        provider = DevIdentityProvider()
        assert provider.is_authenticated({}) is True

    def test_provider_type(self):
        provider = DevIdentityProvider()
        assert provider.provider_type == "dev"


# ---------------------------------------------------------------------------
# ProductionIdentityProvider
# ---------------------------------------------------------------------------


class TestProductionIdentityProvider:
    """Verify ProductionIdentityProvider rejects unauthenticated requests."""

    def test_is_not_authenticated(self):
        provider = ProductionIdentityProvider()
        assert provider.is_authenticated({}) is False

    def test_get_actor_id_raises(self):
        provider = ProductionIdentityProvider()
        with pytest.raises(AuthenticationRequiredError):
            provider.get_actor_id({})

    def test_get_roles_raises(self):
        provider = ProductionIdentityProvider()
        with pytest.raises(AuthenticationRequiredError):
            provider.get_roles({})

    def test_get_organization_id_raises(self):
        provider = ProductionIdentityProvider()
        with pytest.raises(AuthenticationRequiredError):
            provider.get_organization_id({})

    def test_get_facility_id_raises(self):
        provider = ProductionIdentityProvider()
        with pytest.raises(AuthenticationRequiredError):
            provider.get_facility_id({})

    def test_provider_type(self):
        provider = ProductionIdentityProvider()
        assert provider.provider_type == "production"


# ---------------------------------------------------------------------------
# create_identity_provider
# ---------------------------------------------------------------------------


class TestCreateIdentityProvider:
    """Verify factory selects correct provider based on environment."""

    def test_demo_mode_returns_dev(self, monkeypatch):
        monkeypatch.setenv("CCALERT_DEMO_MODE", "true")
        provider = create_identity_provider()
        assert isinstance(provider, DevIdentityProvider)

    def test_production_mode_returns_prod(self, monkeypatch):
        monkeypatch.delenv("CCALERT_DEMO_MODE", raising=False)
        provider = create_identity_provider()
        assert isinstance(provider, ProductionIdentityProvider)


# ---------------------------------------------------------------------------
# TenantContext
# ---------------------------------------------------------------------------


class TestTenantContext:
    """Verify TenantContext enforces organization scope."""

    def test_basic_creation(self):
        ctx = TenantContext(organization_id="org-1", facility_id="fac-1")
        assert ctx.organization_id == "org-1"
        assert ctx.facility_id == "fac-1"

    def test_frozen(self):
        ctx = TenantContext(organization_id="org-1", facility_id="fac-1")
        with pytest.raises(ValidationError):
            ctx.organization_id = "org-2"  # type: ignore[misc]

    def test_empty_org_rejected(self):
        with pytest.raises(ValidationError):
            TenantContext(organization_id="", facility_id="fac-1")

    def test_empty_facility_rejected(self):
        with pytest.raises(ValidationError):
            TenantContext(organization_id="org-1", facility_id="")

    def test_whitespace_org_rejected(self):
        with pytest.raises(ValidationError):
            TenantContext(organization_id="  ", facility_id="fac-1")

    def test_with_facility(self):
        ctx = TenantContext(organization_id="org-1", facility_id="fac-1")
        ctx2 = ctx.with_facility("fac-2")
        assert ctx2.organization_id == "org-1"
        assert ctx2.facility_id == "fac-2"
        assert ctx.facility_id == "fac-1"

    def test_forbid_extra_fields(self):
        with pytest.raises(ValidationError):
            TenantContext(organization_id="org-1", facility_id="fac-1", extra_field="bad")  # type: ignore[call-arg]
