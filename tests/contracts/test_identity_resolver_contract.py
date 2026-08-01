"""IdentityResolver 端口契约测试。"""

from __future__ import annotations

import pytest

from ccalert.ports.errors import IdentityResolutionError
from ccalert.ports.identity_resolver import IdentityType, ResolvedIdentity


class FakeIdentityResolver:
    """假实现，用于契约测试。"""

    _known = {
        ("org-demo", "pat-external-001"): ResolvedIdentity(
            patient_id="pat-internal-001",
            encounter_id="enc-001",
            organization_id="org-demo",
            facility_id="fac-main",
            resolution_rule="hispid_to_patient",
        ),
    }

    async def resolve(
        self,
        organization_id: str,
        source_identity: str,
        identity_type: str,
        *,
        facility_id: str = "",
    ) -> ResolvedIdentity:
        key = (organization_id, source_identity)
        if key in self._known:
            return self._known[key]
        raise IdentityResolutionError(
            f"无法解析: {source_identity}",
            source_identity=source_identity,
            identity_type=identity_type,
        )


class TestIdentityResolverContract:
    @pytest.fixture
    def resolver(self) -> FakeIdentityResolver:
        return FakeIdentityResolver()

    @pytest.mark.asyncio
    async def test_known_identity_resolves(self, resolver: FakeIdentityResolver):
        result = await resolver.resolve("org-demo", "pat-external-001", IdentityType.PATIENT)
        assert result.patient_id == "pat-internal-001"
        assert result.organization_id == "org-demo"

    @pytest.mark.asyncio
    async def test_unknown_identity_raises(self, resolver: FakeIdentityResolver):
        with pytest.raises(IdentityResolutionError):
            await resolver.resolve("org-demo", "nonexistent", IdentityType.PATIENT)

    @pytest.mark.asyncio
    async def test_cross_org_not_confused(self, resolver: FakeIdentityResolver):
        """不同 org 下同名标识不得混淆。"""
        with pytest.raises(IdentityResolutionError):
            await resolver.resolve("org-other", "pat-external-001", IdentityType.PATIENT)

    @pytest.mark.asyncio
    async def test_result_has_resolution_rule(self, resolver: FakeIdentityResolver):
        result = await resolver.resolve("org-demo", "pat-external-001", IdentityType.PATIENT)
        assert result.resolution_rule != ""

    @pytest.mark.asyncio
    async def test_result_is_frozen(self, resolver: FakeIdentityResolver):
        from pydantic import ValidationError

        result = await resolver.resolve("org-demo", "pat-external-001", IdentityType.PATIENT)
        with pytest.raises(ValidationError):
            result.patient_id = "changed"  # type: ignore[misc]
