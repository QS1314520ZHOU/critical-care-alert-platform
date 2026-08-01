"""Tests for three-layer identity model."""

from ccalert.domain.event_generation.deduplication_policy import DeduplicationPolicy


class TestDeduplicationPolicy:
    """Tests for layer 2 — deduplication_key (stable risk stream)."""

    def test_same_scope_same_key(self):
        policy = DeduplicationPolicy()
        k1 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        k2 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        assert k1 == k2

    def test_different_patient_different_key(self):
        policy = DeduplicationPolicy()
        k1 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        k2 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat2",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        assert k1 != k2

    def test_different_encounter_different_key(self):
        policy = DeduplicationPolicy()
        k1 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        k2 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc2",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        assert k1 != k2

    def test_different_rule_different_key(self):
        policy = DeduplicationPolicy()
        k1 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        k2 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-002",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        assert k1 != k2

    def test_different_event_type_different_key(self):
        policy = DeduplicationPolicy()
        k1 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        k2 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="news_high",
            event_domain="clinical_risk",
        )
        assert k1 != k2

    def test_deterministic(self):
        policy = DeduplicationPolicy()
        keys = [
            policy.compute_deduplication_key(
                organization_id="org1",
                facility_id="fac1",
                patient_id="pat1",
                encounter_id="enc1",
                rule_id="RULE-001",
                event_type="sofa_high",
                event_domain="clinical_risk",
            )
            for _ in range(10)
        ]
        assert all(k == keys[0] for k in keys)

    def test_hex_string(self):
        policy = DeduplicationPolicy()
        k = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        assert all(c in "0123456789abcdef" for c in k)


class TestEpisodeKey:
    """Tests for layer 3 — episode_key (specific risk episode)."""

    def test_same_anchor_same_episode(self):
        policy = DeduplicationPolicy()
        dedup = "dedup-abc123"
        ep1 = policy.compute_episode_key(deduplication_key=dedup, anchor_finding_id="f1")
        ep2 = policy.compute_episode_key(deduplication_key=dedup, anchor_finding_id="f1")
        assert ep1 == ep2

    def test_different_anchor_different_episode(self):
        """Different finding_id as anchor → different episode."""
        policy = DeduplicationPolicy()
        dedup = "dedup-abc123"
        ep1 = policy.compute_episode_key(deduplication_key=dedup, anchor_finding_id="f1")
        ep2 = policy.compute_episode_key(deduplication_key=dedup, anchor_finding_id="f2")
        assert ep1 != ep2

    def test_different_dedup_different_episode(self):
        """Different dedup_key + same anchor → different episode."""
        policy = DeduplicationPolicy()
        ep1 = policy.compute_episode_key(deduplication_key="dedup-1", anchor_finding_id="f1")
        ep2 = policy.compute_episode_key(deduplication_key="dedup-2", anchor_finding_id="f1")
        assert ep1 != ep2

    def test_different_patient_different_episode(self):
        """Different patients → different dedup → different episode."""
        policy = DeduplicationPolicy()
        dedup1 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        dedup2 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat2",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        ep1 = policy.compute_episode_key(deduplication_key=dedup1, anchor_finding_id="f1")
        ep2 = policy.compute_episode_key(deduplication_key=dedup2, anchor_finding_id="f1")
        assert ep1 != ep2

    def test_different_encounter_different_episode(self):
        """Different encounters → different dedup → different episode."""
        policy = DeduplicationPolicy()
        dedup1 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        dedup2 = policy.compute_deduplication_key(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc2",
            rule_id="RULE-001",
            event_type="sofa_high",
            event_domain="clinical_risk",
        )
        ep1 = policy.compute_episode_key(deduplication_key=dedup1, anchor_finding_id="f1")
        ep2 = policy.compute_episode_key(deduplication_key=dedup2, anchor_finding_id="f1")
        assert ep1 != ep2

    def test_deterministic(self):
        policy = DeduplicationPolicy()
        eps = [policy.compute_episode_key(deduplication_key="dedup", anchor_finding_id="f1") for _ in range(10)]
        assert all(e == eps[0] for e in eps)
