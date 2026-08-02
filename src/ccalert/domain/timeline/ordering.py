"""Timeline ordering and point-in-time selection.

Provides deterministic sorting and data selection for timeline replay.

Revision semantics:
- Explicit: item B.supersedes_item_id == item A.item_id → B replaces A
- Implicit: same (clinical_time, item_type, logical_signature) → latest available_at wins
- Both must respect point-in-time visibility (available_at <= evaluation_time)
"""

from __future__ import annotations

from datetime import datetime

from ..patient_context import PatientContext
from .models import PatientTimeline, TimelineItem


def sort_timeline_items(items: list[TimelineItem]) -> list[TimelineItem]:
    """Sort timeline items in deterministic order.

    Sort key:
    1. clinical_time ASC
    2. available_at ASC
    3. item_type ASC
    4. item_id ASC

    Same input always produces same order regardless of input order.
    """
    return sorted(
        items,
        key=lambda item: (
            item.clinical_time.isoformat(),
            item.available_at.isoformat(),
            item.item_type.value,
            item.item_id,
        ),
    )


def _get_logical_signature(item: TimelineItem) -> str:
    """Get a stable logical revision key for an item.

    This identifies the same clinical entity across revisions.
    It must distinguish different observation codes, different
    organ support types, etc.

    The key must NOT include item_id (that would prevent grouping
    of revisions with different item_ids).
    """
    if item.observation:
        return f"obs:{item.observation.code}"
    if item.respiratory_support:
        return f"resp:{item.respiratory_support.support_id}"
    if item.circulatory_support:
        return f"circ:{item.circulatory_support.support_id}"
    if item.rrt:
        return f"rrt:{item.rrt.rrt_id}"
    if item.gcs:
        return "gcs:assessment"
    if item.motor:
        return "motor:assessment"
    if item.sedation:
        return f"sed:{item.sedation.sedation_id}"
    if item.delirium:
        return f"del:{item.delirium.administration_id}"
    if item.ceiling:
        return f"ceil:{item.ceiling.context_id}"
    # Fallback: use item_id (no implicit grouping with other items)
    return f"id:{item.item_id}"


def _build_supersedes_map(
    items: list[TimelineItem],
) -> dict[str, list[TimelineItem]]:
    """Build a map from supersedes_item_id → list of items that supersede it."""
    result: dict[str, list[TimelineItem]] = {}
    for item in items:
        if item.supersedes_item_id is not None:
            result.setdefault(item.supersedes_item_id, []).append(item)
    return result


def _resolve_revision_chains(
    items: list[TimelineItem],
    evaluation_time: datetime,
) -> tuple[list[TimelineItem], list[str]]:
    """Resolve explicit supersedes chains to get the latest visible item in each chain.

    Returns (resolved_items, warnings).
    Only considers items visible at evaluation_time.

    Validation rules:
    - All items in a chain must have the same item_type and logical_signature.
    - Circular chains are rejected: items in the cycle are excluded from resolved output.
    - Dangling supersedes (pointing to non-existent item) is recorded as a warning.
    - Cross-code supersedes is recorded as a warning and the chain
      is broken at the mismatch point.
    """
    # Build lookup by item_id
    by_id: dict[str, TimelineItem] = {item.item_id: item for item in items}

    # Build supersedes map (item_id → list of items that supersede it)
    supersedes_map = _build_supersedes_map(items)

    resolved: list[TimelineItem] = []
    warnings: list[str] = []
    processed: set[str] = set()

    # Strategy: for each item that has supersedes_item_id, walk backwards through
    # supersedes_item_id to find the chain root, then walk forward from the root.
    # This handles both linear chains and cycles.
    for seed_item in items:
        if seed_item.supersedes_item_id is None or seed_item.item_id in processed:
            continue

        # Walk backwards to find the root (oldest item in chain).
        # Follow supersedes_item_id: B.supersedes_item_id=A means B supersedes A,
        # so A is older. Walk from B→A→... until we find an item with no
        # supersedes_item_id (the root) or a non-existent item (dangling).
        root_id = seed_item.item_id
        visited_backward: set[str] = set()
        while root_id not in visited_backward:
            visited_backward.add(root_id)
            root = by_id.get(root_id)
            if root is None:
                break  # Dangling reference; will be caught during forward walk
            if root.supersedes_item_id is None:
                break  # This is the root
            root_id = root.supersedes_item_id

        # Walk forward from root
        chain_items: list[TimelineItem] = []
        current_id: str | None = root_id
        visited_forward: set[str] = set()
        chain_valid = True

        while current_id is not None:
            if current_id in visited_forward:
                # Circular chain detected - reject entire chain
                warnings.append(f"circular supersedes chain detected at {current_id}")
                chain_valid = False
                break
            visited_forward.add(current_id)

            current = by_id.get(current_id)
            if current is None:
                # Dangling supersedes reference
                warnings.append(f"dangling supersedes reference to non-existent item '{current_id}'")
                chain_valid = False
                break

            # Validate chain consistency: must have same item_type and logical_signature
            if chain_items:
                root = chain_items[0]
                if current.item_type != root.item_type:
                    warnings.append(
                        f"cross-type supersedes: '{current.item_id}' (type={current.item_type.value}) "
                        f"cannot supersede '{root.item_id}' (type={root.item_type.value})"
                    )
                    chain_valid = False
                    break
                if _get_logical_signature(current) != _get_logical_signature(root):
                    warnings.append(
                        f"cross-code supersedes: '{current.item_id}' "
                        f"(signature={_get_logical_signature(current)}) "
                        f"cannot supersede '{root.item_id}' "
                        f"(signature={_get_logical_signature(root)})"
                    )
                    chain_valid = False
                    break

            chain_items.append(current)
            processed.add(current_id)

            # Find the item that supersedes this one (goes forward in chain)
            superseding = supersedes_map.get(current_id, [])
            if superseding:
                # Take the latest supersedes by available_at, then revision, then item_id
                latest = max(
                    superseding,
                    key=lambda x: (
                        x.available_at.isoformat(),
                        x.revision,
                        x.item_id,
                    ),
                )
                current_id = latest.item_id
            else:
                current_id = None

        if not chain_items or not chain_valid:
            continue

        # From the chain, select the latest visible item
        visible_in_chain = [
            it for it in chain_items if it.clinical_time <= evaluation_time and it.available_at <= evaluation_time
        ]

        if visible_in_chain:
            # Select: latest available_at, then latest revision, then latest item_id
            best = max(
                visible_in_chain,
                key=lambda x: (
                    x.available_at.isoformat(),
                    x.revision,
                    x.item_id,
                ),
            )
            resolved.append(best)

    return resolved, warnings


def _resolve_implicit_revisions(
    items: list[TimelineItem],
    evaluation_time: datetime,
    already_resolved_ids: set[str],
) -> list[TimelineItem]:
    """Resolve implicit revisions for items NOT part of explicit chains.

    Groups by (clinical_time, item_type, logical_signature).
    Within each group, selects the latest visible item.
    """
    visible = [
        item
        for item in items
        if item.item_id not in already_resolved_ids
        and item.clinical_time <= evaluation_time
        and item.available_at <= evaluation_time
    ]

    # Group by (clinical_time, item_type, logical_signature)
    groups: dict[tuple[str, str, str], TimelineItem] = {}
    for item in visible:
        key = (
            item.clinical_time.isoformat(),
            item.item_type.value,
            _get_logical_signature(item),
        )
        existing = groups.get(key)
        if existing is None:
            groups[key] = item
        else:
            # Select: latest available_at, then latest revision, then latest item_id
            candidate = max(
                [existing, item],
                key=lambda x: (
                    x.available_at.isoformat(),
                    x.revision,
                    x.item_id,
                ),
            )
            groups[key] = candidate

    return list(groups.values())


def select_items_for_evaluation(
    items: list[TimelineItem],
    evaluation_time: datetime,
) -> tuple[list[TimelineItem], list[str]]:
    """Select items visible at evaluation_time, resolving revisions.

    Revision resolution order:
    1. Explicit supersedes chains (item.supersedes_item_id)
    2. Implicit grouping by (clinical_time, item_type, logical_signature)

    Within each group, selection rule:
    1. available_at <= evaluation_time (visibility)
    2. Latest available_at wins
    3. Tie: latest revision wins
    4. Tie: latest item_id wins (deterministic)

    Different observation codes at the same clinical_time are NOT
    treated as revisions of each other.

    Returns (selected_items, warnings).
    """
    # Step 1: Resolve explicit supersedes chains
    explicit_resolved, warnings = _resolve_revision_chains(items, evaluation_time)
    explicit_ids = {item.item_id for item in explicit_resolved}

    # Step 2: Resolve implicit revisions for remaining items
    implicit_resolved = _resolve_implicit_revisions(items, evaluation_time, explicit_ids)

    # Step 3: Merge and sort
    all_resolved = explicit_resolved + implicit_resolved
    return sort_timeline_items(all_resolved), warnings


def build_point_in_time_context(
    timeline: PatientTimeline,
    evaluation_time: datetime,
    dept_code: str = "",
    bed_code: str = "",
    weight_kg: float | None = None,
) -> tuple[PatientContext, list[str], list[str]]:
    """Build a PatientContext for a specific evaluation point.

    Returns (context, excluded_item_ids, warnings).
    Only includes data visible at evaluation_time.
    """
    selected, warnings = select_items_for_evaluation(timeline.items, evaluation_time)
    selected_ids = {item.item_id for item in selected}

    # Collect excluded items
    excluded_ids = [item.item_id for item in timeline.items if item.item_id not in selected_ids]

    # Build context from selected items
    observations = [item.observation for item in selected if item.observation]
    resp_supports = [item.respiratory_support for item in selected if item.respiratory_support]
    circ_supports = [item.circulatory_support for item in selected if item.circulatory_support]
    rrt_records = [item.rrt for item in selected if item.rrt]
    gcs = [item.gcs for item in selected if item.gcs]
    motor = [item.motor for item in selected if item.motor]
    sedation = [item.sedation for item in selected if item.sedation]
    delirium = [item.delirium for item in selected if item.delirium]
    ceiling = [item.ceiling for item in selected if item.ceiling]
    med_orders = [item.medication_order for item in selected if item.medication_order]
    med_admins = [item.medication_administration for item in selected if item.medication_administration]
    procedures = [item.procedure for item in selected if item.procedure]
    device_bindings = [item.device_binding for item in selected if item.device_binding]
    clinical_events = [item.clinical_event for item in selected if item.clinical_event]
    dq_issues = [item.data_quality_issue for item in selected if item.data_quality_issue]

    context = PatientContext(
        organization_id=timeline.organization_id,
        facility_id=timeline.facility_id,
        patient_id=timeline.patient_id,
        encounter_id=timeline.encounter_id,
        encounter_type="inpatient",
        dept_code=dept_code,
        bed_code=bed_code,
        snapshot_time=evaluation_time,
        weight_kg=weight_kg,
        observations=observations,
        medication_orders=med_orders,
        medication_administrations=med_admins,
        procedures=procedures,
        device_bindings=device_bindings,
        clinical_events=clinical_events,
        respiratory_supports=resp_supports,
        circulatory_supports=circ_supports,
        rrt_records=rrt_records,
        gcs_assessments=gcs,
        motor_assessments=motor,
        sedation_episodes=sedation,
        delirium_administrations=delirium,
        ceiling_contexts=ceiling,
        data_quality_issues=dq_issues,
    )

    return context, excluded_ids, warnings
