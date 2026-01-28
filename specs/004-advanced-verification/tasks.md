# Tasks: Advanced Network Verification

**Input**: Design documents from `/specs/004-advanced-verification/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/openapi.yaml

**Tests**: Test tasks are included as the feature specification emphasizes verification and quality (Constitution IV: Test-First Verification Workflow).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- **Backend**: `backend/src/` (Python 3.11, FastAPI)
- **Frontend**: `frontend/src/` (JavaScript ES2022, React)
- **Tests**: `backend/tests/`, `frontend/tests/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and shared model definitions

- [x] T001 Extend Pydantic models with Protocol enum and base verification types in backend/src/models/verification.py
- [x] T002 [P] Add new route imports in backend/src/api/verification_api.py
- [x] T003 [P] Add advanced verification service imports in frontend/src/services/verificationService.js

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**CRITICAL**: No user story work can begin until this phase is complete

- [x] T004 Implement result caching mechanism for export functionality in backend/src/services/verification_service.py
- [x] T005 [P] Add Protocol, ReachabilityStatus, ACLAction enums to backend/src/models/verification.py
- [x] T006 [P] Add IssueSeverity, IssueCategory enums to backend/src/models/verification.py
- [x] T007 Create FlowTrace and FlowTraceHop models in backend/src/models/verification.py
- [x] T008 [P] Add export result endpoint GET /verification/export in backend/src/api/verification_api.py
- [x] T009 [P] Add frontend export utility function in frontend/src/services/verificationService.js

**Checkpoint**: Foundation ready - user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - Protocol-Specific Reachability Testing (Priority: P1) MVP

**Goal**: Enable network engineers to specify protocols (ICMP/TCP/UDP) for reachability verification

**Independent Test**: Run reachability test with protocol selection, verify protocol-specific results are returned

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [x] T010 [P] [US1] Unit test for protocol reachability in backend/tests/unit/test_verification_service.py::test_protocol_reachability
- [x] T011 [P] [US1] API test for POST /verification/reachability in backend/tests/unit/test_verification_api.py::test_reachability_with_protocol

### Implementation for User Story 1

- [x] T012 [P] [US1] Create ProtocolReachabilityRequest model in backend/src/models/verification.py
- [x] T013 [US1] Implement verify_reachability_with_protocol method using HeaderConstraints.ipProtocols in backend/src/services/verification_service.py
- [x] T014 [US1] Add POST /verification/reachability endpoint in backend/src/api/verification_api.py
- [x] T015 [P] [US1] Add protocol dropdown (ICMP/TCP/UDP) to VerificationPanel in frontend/src/components/VerificationPanel.js
- [x] T016 [US1] Add port number input field (enabled for TCP/UDP) in frontend/src/components/VerificationPanel.js
- [x] T017 [US1] Update verificationService.js to call protocol reachability API in frontend/src/services/verificationService.js
- [x] T018 [US1] Display blocking ACL information when UNREACHABLE in frontend/src/components/VerificationPanel.js

**Checkpoint**: At this point, User Story 1 should be fully functional - users can verify reachability with specific protocols

---

## Phase 4: User Story 2 - Bulk Reachability Testing (Priority: P1) MVP

**Goal**: Enable one-click testing of reachability from all nodes to a specified destination

**Independent Test**: Enter destination IP, click "Test from all nodes", verify results list shows all nodes with status

### Tests for User Story 2

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [x] T019 [P] [US2] Unit test for bulk reachability with parallel execution in backend/tests/unit/test_verification_service.py::test_bulk_reachability
- [x] T020 [P] [US2] API test for POST /verification/bulk-reachability in backend/tests/unit/test_verification_api.py::test_bulk_reachability_endpoint

### Implementation for User Story 2

- [x] T021 [P] [US2] Create BulkReachabilityRequest model in backend/src/models/verification.py
- [x] T022 [P] [US2] Create BulkReachabilityResult and NodeReachabilityResult models in backend/src/models/verification.py
- [x] T023 [US2] Implement verify_bulk_reachability method with ThreadPoolExecutor in backend/src/services/verification_service.py
- [x] T024 [US2] Add POST /verification/bulk-reachability endpoint in backend/src/api/verification_api.py
- [x] T025 [P] [US2] Create BulkReachabilityResults component in frontend/src/components/BulkReachabilityResults.js
- [x] T026 [US2] Add "Bulk Reachability" tab to VerificationPanel in frontend/src/components/VerificationPanel.js
- [x] T027 [US2] Implement bulk test result display with status icons (REACHABLE/UNREACHABLE/ERROR) in frontend/src/components/BulkReachabilityResults.js
- [x] T028 [US2] Add click handler to show detailed flow trace for each node result in frontend/src/components/BulkReachabilityResults.js
- [x] T029 [US2] Add max_parallel configuration option to VerificationPanel in frontend/src/components/VerificationPanel.js

**Checkpoint**: At this point, User Stories 1 AND 2 should both work - users can test individual and bulk reachability

---

## Phase 5: User Story 3 - ACL Unreachable Rule Detection (Priority: P2)

**Goal**: Detect shadowed ACL rules that can never match any traffic

**Independent Test**: Run ACL analysis, verify shadowed rules list is displayed with blocking rule information

### Tests for User Story 3

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [x] T030 [P] [US3] Unit test for ACL unreachable detection using filterLineReachability in backend/tests/unit/test_verification_service.py::test_acl_unreachable_rules
- [x] T031 [P] [US3] API test for POST /verification/acl-unreachable in backend/tests/unit/test_verification_api.py::test_acl_unreachable_endpoint

### Implementation for User Story 3

- [x] T032 [P] [US3] Create ACLUnreachableRuleRequest model in backend/src/models/verification.py
- [x] T033 [P] [US3] Create ShadowedRule and ACLUnreachableRuleResult models in backend/src/models/verification.py
- [x] T034 [US3] Implement detect_acl_unreachable_rules method using bf.q.filterLineReachability in backend/src/services/verification_service.py
- [x] T035 [US3] Add POST /verification/acl-unreachable endpoint in backend/src/api/verification_api.py
- [x] T036 [P] [US3] Create ACLAnalysisPanel component in frontend/src/components/ACLAnalysisPanel.js
- [x] T037 [US3] Display shadowed rules with blocking rule details in frontend/src/components/ACLAnalysisPanel.js
- [x] T038 [US3] Add click handler to highlight blocking rule when shadowed rule is selected in frontend/src/components/ACLAnalysisPanel.js

**Checkpoint**: Users can now detect shadowed ACL rules

---

## Phase 6: User Story 4 - Node Failure Simulation (Priority: P2)

**Goal**: Simulate node/interface failures and verify alternate path existence

**Independent Test**: Right-click node in topology, select "Failure Simulation", verify alternate path or SPOF warning is shown

### Tests for User Story 4

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [x] T039 [P] [US4] Unit test for failure simulation using PathConstraints.forbiddenLocations in backend/tests/unit/test_verification_service.py::test_failure_simulation
- [x] T040 [P] [US4] API test for POST /verification/failure-simulation in backend/tests/unit/test_verification_api.py::test_failure_simulation_endpoint

### Implementation for User Story 4

- [x] T041 [P] [US4] Create FailureSimulationRequest model in backend/src/models/verification.py
- [x] T042 [P] [US4] Create FailureSimulationResult model in backend/src/models/verification.py
- [x] T043 [US4] Implement simulate_failure method using PathConstraints with forbiddenLocations in backend/src/services/verification_service.py
- [x] T044 [US4] Add POST /verification/failure-simulation endpoint in backend/src/api/verification_api.py
- [x] T045 [P] [US4] Create FailureSimulationPanel component in frontend/src/components/FailureSimulationPanel.js
- [x] T046 [US4] Add right-click context menu "Failure Simulation" option to topology visualization in frontend/src/components/TopologyVisualization.js
- [x] T047 [US4] Display alternate path or SPOF warning in FailureSimulationPanel in frontend/src/components/FailureSimulationPanel.js
- [x] T048 [US4] Add node/interface list selection for multi-failure simulation in frontend/src/components/FailureSimulationPanel.js

**Checkpoint**: Users can simulate failures and detect SPOFs

---

## Phase 7: User Story 5 - ACL Change Diff Verification (Priority: P3)

**Goal**: Compare ACL behavior between two snapshots to detect permit/deny changes

**Independent Test**: Select two snapshots, run ACL diff, verify permit-to-deny and deny-to-permit changes are listed

### Tests for User Story 5

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [x] T049 [P] [US5] Unit test for ACL diff using searchFilters comparison in backend/tests/unit/test_verification_service.py::test_acl_diff
- [x] T050 [P] [US5] API test for POST /verification/acl-diff in backend/tests/unit/test_verification_api.py::test_acl_diff_endpoint

### Implementation for User Story 5

- [x] T051 [P] [US5] Create ACLDiffRequest model in backend/src/models/verification.py
- [x] T052 [P] [US5] Create ACLDiffResult and ACLBehaviorChange models in backend/src/models/verification.py
- [x] T053 [US5] Implement compare_acl_behavior method using searchFilters on both snapshots in backend/src/services/verification_service.py
- [x] T054 [US5] Add POST /verification/acl-diff endpoint in backend/src/api/verification_api.py
- [x] T055 [US5] Add "ACL Diff" tab to ACLAnalysisPanel with snapshot selection in frontend/src/components/ACLAnalysisPanel.js
- [x] T056 [US5] Display permit-to-deny and deny-to-permit changes with filter details in frontend/src/components/ACLAnalysisPanel.js

**Checkpoint**: Users can compare ACL behavior between snapshots

---

## Phase 8: User Story 6 - Pre-Deployment Configuration Validation (Priority: P3)

**Goal**: Validate configuration files before deployment for syntax and logical issues

**Independent Test**: Upload config file or select snapshot, run validation, verify issues (errors/warnings) are displayed

### Tests for User Story 6

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [x] T057 [P] [US6] Unit test for config validation using parseWarning and initIssues in backend/tests/unit/test_verification_service.py::test_config_validation
- [x] T058 [P] [US6] API test for POST /verification/config-validation in backend/tests/unit/test_verification_api.py::test_config_validation_endpoint

### Implementation for User Story 6

- [x] T059 [P] [US6] Create ConfigValidationRequest model in backend/src/models/verification.py
- [x] T060 [P] [US6] Create ConfigValidationResult and ConfigIssue models in backend/src/models/verification.py
- [x] T061 [US6] Implement validate_config method using bf.q.parseWarning, initIssues, undefinedReferences, unusedStructures in backend/src/services/verification_service.py
- [x] T062 [US6] Add POST /verification/config-validation endpoint in backend/src/api/verification_api.py
- [x] T063 [P] [US6] Add "Config Validation" tab to VerificationPanel in frontend/src/components/VerificationPanel.js (Created ConfigValidationPanel.js)
- [x] T064 [US6] Display validation issues grouped by severity (ERROR/WARNING/INFO) in frontend/src/components/VerificationPanel.js (in ConfigValidationPanel.js)
- [x] T065 [US6] Show issue details with file name, line number, and suggestion in frontend/src/components/VerificationPanel.js (in ConfigValidationPanel.js)

**Checkpoint**: Users can validate configurations before deployment

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [x] T066 [P] Add Japanese UI labels for all new verification features in frontend/src/components/
- [x] T067 [P] Add loading spinners and progress indicators for long-running operations in frontend/src/components/VerificationPanel.js
- [x] T068 Add error handling for Batfish connection failures in backend/src/services/verification_service.py
- [x] T069 [P] Add debug mode to show raw Batfish query results in backend/src/services/verification_service.py
- [x] T070 Run quickstart.md validation for all 6 user stories
- [x] T071 Performance optimization: add timeout handling for individual queries in backend/src/services/verification_service.py

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phase 3-8)**: All depend on Foundational phase completion
  - User stories can proceed in parallel (if staffed)
  - Or sequentially in priority order (P1 → P2 → P3)
- **Polish (Phase 9)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 2 (P1)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 3 (P2)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 4 (P2)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 5 (P3)**: Can start after Foundational (Phase 2) - May reuse ACLAnalysisPanel from US3
- **User Story 6 (P3)**: Can start after Foundational (Phase 2) - No dependencies on other stories

### Within Each User Story

- Tests MUST be written and FAIL before implementation
- Models before services
- Services before endpoints
- Backend before frontend
- Core implementation before integration

### Parallel Opportunities

- All Setup tasks can run in parallel
- All Foundational tasks marked [P] can run in parallel
- Once Foundational phase completes, all user stories can start in parallel
- All tests for a user story marked [P] can run in parallel
- Models within a story marked [P] can run in parallel

---

## Parallel Example: User Story 1

```bash
# Launch all tests for User Story 1 together:
Task T010: "Unit test for protocol reachability in backend/tests/unit/test_verification_service.py"
Task T011: "API test for POST /verification/reachability in backend/tests/unit/test_verification_api.py"

# Launch model creation:
Task T012: "Create ProtocolReachabilityRequest model in backend/src/models/verification.py"
```

## Parallel Example: User Story 2

```bash
# Launch all tests for User Story 2 together:
Task T019: "Unit test for bulk reachability in backend/tests/unit/test_verification_service.py"
Task T020: "API test for POST /verification/bulk-reachability in backend/tests/unit/test_verification_api.py"

# Launch model creation in parallel:
Task T021: "Create BulkReachabilityRequest model in backend/src/models/verification.py"
Task T022: "Create BulkReachabilityResult and NodeReachabilityResult models in backend/src/models/verification.py"
```

---

## Implementation Strategy

### MVP First (User Stories 1 & 2 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1 (Protocol-Specific Reachability)
4. Complete Phase 4: User Story 2 (Bulk Reachability Testing)
5. **STOP and VALIDATE**: Test User Stories 1 & 2 independently
6. Deploy/demo if ready - core verification functionality is complete

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add User Story 1 → Test independently → Protocol reachability available
3. Add User Story 2 → Test independently → Bulk testing available (MVP!)
4. Add User Story 3 → Test independently → ACL analysis available
5. Add User Story 4 → Test independently → Failure simulation available
6. Add User Story 5 → Test independently → ACL diff available
7. Add User Story 6 → Test independently → Config validation available
8. Each story adds value without breaking previous stories

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: User Story 1 (Protocol Reachability)
   - Developer B: User Story 2 (Bulk Reachability)
3. After P1 complete:
   - Developer A: User Story 3 (ACL Unreachable)
   - Developer B: User Story 4 (Failure Simulation)
4. After P2 complete:
   - Developer A: User Story 5 (ACL Diff)
   - Developer B: User Story 6 (Config Validation)

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Verify tests fail before implementing
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- All user stories use existing Batfish questions (Constitution I: Batfish-First Integration)
