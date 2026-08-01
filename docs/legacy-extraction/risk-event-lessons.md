# Risk Event Generation — Legacy Extraction Lessons

## Reference Files Consulted

1. `D:\icu-alert-system\backend\app\alert_engine\base.py` — `_create_alert()`, `_is_suppressed()`, `_escalate_alert()` functions
2. `D:\icu-alert-system\backend\app\alert_engine\alert_classification.py` — episode chain logic (`alert_episode_id`)
3. `D:\icu-alert-system\backend\app\routers\alerts.py` — acknowledge/disposition endpoints
4. `D:\icu-alert-system\backend\app\alert_engine\alert_actionability.py` — `acknowledge_alert()`, `disposition_alert()`

## Extracted Business Semantics

### Alert Deduplication

**Old system**: Uses `_is_suppressed()` with two dimensions:
- Same rule within N seconds (`same_rule_seconds`)
- Max alerts per patient per hour (`max_per_hour`)

**New system**: Uses deterministic SHA-256 deduplication keys based on:
- `organization_id + facility_id + patient_id + encounter_id + rule_id + episode_key`
- Episode key includes rule_id + event_type + event_domain + input_snapshot_hash
- Same finding retry returns `IGNORE + exact_duplicate` (idempotent)

### Alert Suppression

**Old system**: Time-based suppression with configurable windows. Suppresses if:
- Same rule fired within `same_rule_seconds`
- Patient hit `max_per_hour` limit

**New system**: Eligibility policy with configurable thresholds:
- Stale finding threshold (default 24h)
- Result status allowlist
- Data quality blocking patterns
- Rulepack approval requirements

### Alert Creation

**Old system**: `_create_alert()` in `base.py`:
1. Builds alert document with metadata
2. Applies classification (7-dimension taxonomy)
3. Generates explanation (AI-powered in old system, deterministic in new)
4. Initializes actionability score
5. Persists to MongoDB
6. Broadcasts via WebSocket

**New system**: `RiskEventService.generate()`:
1. Eligibility check (EventGenerationPolicy)
2. Severity mapping (SeverityMappingPolicy)
3. Deduplication key computation (DeduplicationPolicy)
4. Query existing events (Repository)
5. Decision: CREATE/REFRESH/ESCALATE/REOPEN/IGNORE
6. Persist via UoW
7. Return structured result (no notification in this phase)

### Alert Escalation

**Old system**: `_escalate_alert()`:
- Closes original alert (`is_active=False`, `escalated_to`)
- Creates new alert with `escalation_of`, `previous_priority`, `priority_history`
- New rule_id bypasses same-rule suppression

**New system**: EventGenerationAction.ESCALATE:
- Severity only increases (never decreases)
- Priority follows explicit policy
- Preserves `first_detected_at`
- Increments version
- Records `source_finding_id`

### Alert Reopen

**Old system**: Not explicitly implemented as a separate flow. Alerts are recreated.

**New system**: EventGenerationAction.REOPEN:
- Only from RESOLVED status
- Within configurable reopen window (default 72h)
- Uses state machine: RESOLVED → OPEN
- Preserves original episode tracking
- Increments version

### Episode Tracking

**Old system**: `alert_episode_id` field links related alerts:
- Inherited during escalation
- Same patient + rule + clinical event = same episode

**New system**: `episode_key` computed from:
- `rule_id + event_type + event_domain + input_snapshot_hash`
- Different input snapshots create different episode keys (allows refresh)
- Same episode key → same deduplication key (within scope)

### Acknowledge/Disposition/Review

**Old system**:
- `acknowledge_alert()`: Marks alert as acknowledged, records actor and time
- `disposition_alert()`: Clinical review with outcome (resolved, false positive, etc.)
- Separate `clinical_review` vs quick `feedback`

**New system**: LifecycleService handles state transitions:
- OPEN → ACKNOWLEDGED → ASSESSING → ACTION_IN_PROGRESS → PENDING_REVIEW → RESOLVED
- RESOLVED → OPEN (reopen)
- Terminal states: DISMISSED_FALSE_POSITIVE, CANCELLED_DATA_ERROR

## Rejected Architecture Patterns

### AlertEngine Mixin Pattern

**Old**: `BaseEngine` with mixins for different scanner types. Each scanner inherits from `BaseEngine` and uses `self._create_alert()`, `self._is_suppressed()`.

**Rejected because**: Tight coupling, implicit global state, hard to test in isolation.

**New**: Pure domain services with injected dependencies. No inheritance hierarchy.

### MongoDB Direct Access

**Old**: `self.db.col("alert_records").insert_one(alert_doc)` — direct MongoDB access in business logic.

**Rejected because**: Infrastructure coupling, hard to test, no transactional guarantees.

**New**: Repository Protocol + UnitOfWork pattern. In-memory implementation for testing.

### Hardcoded Clinical Thresholds

**Old**: Thresholds scattered across scanner implementations.

**Rejected because**: Hard to audit, impossible to change without code deployment.

**New**: SeverityMappingPolicy with injectable threshold configuration.

### AI-Powered Explanations

**Old**: `_generate_alert_explanation()` uses LLM to generate human-readable explanations.

**Rejected because**: Non-deterministic, latency, cost, hallucination risk.

**New**: Deterministic evidence and missing_data preservation. Explanations deferred to notification phase.

## Security Risks Identified

1. **PII in logs**: Old system logs `patient_name`, `patient_id` directly. New system avoids PII in logs/exceptions.

2. **Unscoped queries**: Old system queries by `patient_id` without organization scope. New system requires `organization_id` in all queries.

3. **Implicit global state**: Old `BaseEngine` has `self.db`, `self.ws` as instance variables. New system uses dependency injection.

4. **No optimistic locking**: Old system uses MongoDB without version control. New system implements optimistic locking.

5. **Datetime naive**: Old system uses `datetime.now()` without timezone. New system requires timezone-aware datetimes.

## Deferred to Notification/Persistence Phase

1. **WebSocket broadcasting** — `_broadcast_alert()` in old system
2. **Redis pub/sub** — `publish_event()` for worker coordination
3. **AI explanation generation** — `_generate_alert_explanation()`
4. **Actionability scoring** — `_initialize_alert_actionability()`
5. **Route target determination** — Based on `alert_domain` and `priority`
6. **Delivery tracking** — `DeliveryRecord` for notification delivery status
7. **Outbox pattern** — For reliable event publishing
8. **MongoDB persistence** — Actual database implementation
9. **Patient context building** — From multiple data sources

## What Was NOT Copied

1. ❌ FastAPI routers (`routers/alerts.py`)
2. ❌ MongoDB database access (`database.py`)
3. ❌ WebSocket manager (`ws_manager.py`)
4. ❌ Redis worker/task queue (`task_queue.py`)
5. ❌ AlertEngine base class (`base.py`)
6. ❌ Mixin patterns
7. ❌ Hardcoded clinical thresholds
8. ❌ AI model integration
9. ❌ Patient data/PII
10. ❌ Connection strings/secrets
11. ❌ `.env` files
12. ❌ Model weights
13. ❌ Database exports

## What Was Extracted (Business Logic Only)

1. ✅ Deduplication semantics (scope-based key computation)
2. ✅ Suppression semantics (eligibility policy)
3. ✅ Escalation semantics (severity-only-up, version increment)
4. ✅ Reopen semantics (state machine, time window)
5. ✅ Episode tracking (key computation)
6. ✅ State machine transitions (OPEN → ... → RESOLVED)
7. ✅ Acknowledge/disposition/review flow
8. ✅ Clinical safety rules (no downgrade, fail-closed)
