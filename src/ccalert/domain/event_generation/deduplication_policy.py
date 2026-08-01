"""Three-layer identity model for RiskEvent generation.

Layer 1 — finding_id (already in RiskFinding)
    = scope + rule + evaluation_time + input_snapshot_hash
    Identifies one specific evaluation result.

Layer 2 — deduplication_key
    = SHA256(org + fac + pat + enc + rule + event_type + event_domain)
    Identifies a stable risk stream within one encounter.
    Multiple episodes can share the same deduplication_key.

Layer 3 — episode_key
    = SHA256(deduplication_key + episode_anchor_finding_id)
    Identifies one specific clinical risk episode.
    A new anchor finding_id creates a new episode.
"""

from __future__ import annotations

import hashlib


class DeduplicationPolicy:
    """Computes deterministic deduplication and episode keys.

    Uses SHA-256 (not Python hash()) for stability across runs.
    """

    def compute_deduplication_key(
        self,
        *,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        encounter_id: str,
        rule_id: str,
        event_type: str,
        event_domain: str,
    ) -> str:
        """Compute the deduplication_key for a risk stream.

        This key identifies a stable risk stream within one encounter:
        same patient + encounter + rule + event_type + event_domain.
        Multiple episodes (CREATE after window/terminal) share this key.
        """
        material = "|".join(
            [
                f"org:{organization_id.strip()}",
                f"fac:{facility_id.strip()}",
                f"pat:{patient_id.strip()}",
                f"enc:{encounter_id.strip()}",
                f"rule:{rule_id.strip()}",
                f"type:{event_type.strip()}",
                f"domain:{event_domain.strip()}",
            ]
        )
        return hashlib.sha256(material.encode("utf-8")).hexdigest()

    def compute_episode_key(
        self,
        *,
        deduplication_key: str,
        anchor_finding_id: str,
    ) -> str:
        """Compute the episode_key for a specific risk episode.

        The anchor_finding_id is the finding that created this episode.
        - CREATE: current finding_id becomes the anchor
        - REFRESH/ESCALATE/REOPEN: preserve existing episode_key (same anchor)
        - New episode (window expired / terminal): new anchor → new episode_key
        """
        material = f"{deduplication_key}|anchor:{anchor_finding_id.strip()}"
        return hashlib.sha256(material.encode("utf-8")).hexdigest()[:24]


class DeduplicationKeys:
    """Result of deduplication key computation."""

    __slots__ = ("deduplication_key", "episode_key")

    def __init__(self, deduplication_key: str, episode_key: str) -> None:
        self.deduplication_key = deduplication_key
        self.episode_key = episode_key

    def __repr__(self) -> str:
        return f"DeduplicationKeys(dedup={self.deduplication_key[:16]}..., episode={self.episode_key})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DeduplicationKeys):
            return NotImplemented
        return self.deduplication_key == other.deduplication_key and self.episode_key == other.episode_key

    def __hash__(self) -> int:
        return hash((self.deduplication_key, self.episode_key))
