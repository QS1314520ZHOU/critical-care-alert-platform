# ADR 005: Clinical Data Integration Boundary

## Status

Accepted

## Date

2026-08-03

## Context

The critical care alert platform requires integration with clinical data sources including HIS (Hospital Information System), EMR (Electronic Medical Records), ADT (Admission, Discharge, Transfer), LIS (Laboratory Information System), bedside monitors, and FHIR servers. 

The current implementation has the following issues:
1. Frontend pages directly hardcode organization and facility IDs
2. No clear boundary between platform API and external clinical systems
3. Patient data creation is available to all users without proper role-based access control
4. No standardized approach for data synchronization from external systems

## Decision

We will establish a clear clinical data integration boundary with the following principles:

### 1. Browser Page API Boundary

Browser pages ONLY call platform同源 APIs:
- `/api/v1/*` endpoints

Browser pages are PROHIBITED from:
- Directly connecting to PostgreSQL
- Directly connecting to HIS/EMR/LIS
- Directly calling third-party FHIR servers
- Hardcoding patient, encounter, event, task, or notification arrays in HTML
- Using localStorage as a business data source
- Simulating API responses in pages
- Constructing patient_id from display names
- Generating patient_id from array indices
- Auto-creating patients to fill empty API results

Correct boundary:
```
Browser Page → FastAPI → Application Service / Query Service → Repository → Memory/PostgreSQL/Future External Adapters
```

### 2. Platform API Architecture

The platform API acts as a facade:
- Exposes standardized RESTful endpoints
- Abstracts underlying storage implementation
- Handles authentication and authorization
- Manages data validation and business rules
- Provides consistent error handling

### 3. External System Integration

External clinical systems (HIS, EMR, ADT, LIS, FHIR) are integrated through backend adapters:
- Adapters run server-side, not in the browser
- Use industry-standard protocols (HL7, FHIR, DICOM)
- Implement idempotent sync operations
- Include retry and dead-letter mechanisms
- Maintain audit trails

### 4. Data Source Separation

Three distinct data sources:

1. **API Synchronized Data**
   - Official patient data from platform backend
   - Backend may sync from HIS/EMR/ADT/FHIR
   - Marked with source metadata

2. **Demo Data**
   - Only available when `CCALERT_DEMO_MODE=true`
   - Clearly marked as "演示数据"
   - Never mixed with production synchronized data
   - Uses fictional IDs with demo prefix

3. **Manual Entry Data**
   - Only for administrator or data_steward roles
   - Clearly marked as "手工补录"
   - Not part of normal clinical workflow
   - Requires explicit authorization

### 5. Authentication and Authorization

- Browser pages call `GET /api/v1/session/current` to get session info
- Session provides: `authenticated`, `demo_mode`, `actor_id`, `organization_id`, `facility_id`, `roles`
- Pages use session data for API calls, not hardcoded values
- Role-based access control enforced server-side:
  - `nurse`, `clinician`, `physician`: Read-only access
  - `administrator`, `data_steward`: Can create demo/manual entry data

### 6. Resource ID Validation

All resource IDs (patient_id, encounter_id, etc.) must be validated before use:
- Must be a non-empty string
- Cannot be "null" or "undefined"
- Cannot contain control characters
- Must be URL-encoded before use in paths
- Server-side validation as second defense layer

### 7. API Client Requirements

The `clinical-api.js` module provides:
- Unified request handling with proper headers
- AbortController support for request cancellation
- GET request deduplication
- POST mutation protection (no double submit)
- Comprehensive error handling (401, 403, 404, 409, 422, 429, 500, 503)
- No sensitive data logging
- Resource ID validation before URL construction

### 8. Data Synchronization

Future external system synchronization will follow:
- Use external business keys and idempotent keys
- Include source, organization, facility, and sync timestamp
- Never fake success on sync failure
- Implement retry with exponential backoff
- Maintain dead-letter queue for failed syncs
- Complete audit trail

## Consequences

### Positive

1. **Security**: Clear boundary prevents browser from accessing backend systems directly
2. **Maintainability**: Standardized API client reduces code duplication
3. **Scalability**: External system adapters can be added without frontend changes
4. **Compliance**: Role-based access control ensures proper data access
5. **Reliability**: Idempotent operations and retry mechanisms improve data consistency

### Negative

1. **Complexity**: Additional abstraction layer adds some complexity
2. **Performance**: Extra API calls for session and validation
3. **Development overhead**: Need to maintain API client and adapters

### Neutral

1. **Migration path**: Existing pages can be gradually migrated to use API client
2. **Testing**: Requires both unit tests for adapters and integration tests for API

## Implementation Notes

### Phase 1 (Current - M12A)
- [x] Fix patient selection and modal state bugs
- [x] Create `clinical-api.js` API client
- [x] Migrate `patient-monitor.html` to API-driven
- [x] Implement resource ID validation
- [x] Add session integration
- [x] Establish demo/production/manual entry boundaries

### Phase 2 (M12B/M12C)
- [ ] Migrate other pages to use `clinical-api.js`
- [ ] Implement full demo bootstrap with idempotent creation
- [ ] Add data steward role and manual entry workflow

### Phase 3 (M13+)
- [ ] Implement ADT synchronization (admission, transfer, discharge)
- [ ] Implement patient master index
- [ ] Implement FHIR Patient/Encounter/Observation adapters
- [ ] Add sync status monitoring
- [ ] Implement retry and dead-letter mechanisms
- [ ] Add comprehensive audit logging

## References

- [HL7 FHIR R4 Specification](https://www.hl7.org/fhir/)
- [HL7 v2.x Messaging Standard](https://www.hl7.org/implement/standards/product_brief.cfm?product_id=51)
- [OWASP API Security Top 10](https://owasp.org/API-Security/)
- [WCAG 2.1 Accessibility Guidelines](https://www.w3.org/WAI/WCAG21/quickref/)
