"""
API tests for verification endpoints - Advanced verification features.

Tests for Feature 004: Advanced Network Verification
- US1: POST /verification/reachability/protocol (T011)
- US2: POST /verification/bulk-reachability (T020)
- US3: POST /verification/acl-unreachable (T031)
- US4: POST /verification/failure-simulation (T040)
- US5: POST /verification/acl-diff (T050)
- US6: POST /verification/config-validation (T058)
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime
from fastapi.testclient import TestClient
from fastapi import FastAPI

from src.models.verification import (
    VerificationResult,
    BulkReachabilityResult,
    NodeReachabilityResult,
    ACLUnreachableRuleResult,
    ShadowedRule,
    FailureSimulationResult,
    ACLDiffResult,
    ACLBehaviorChange,
    ConfigValidationResult,
    ConfigIssue,
    Protocol,
    ReachabilityStatus,
    ACLAction,
    IssueSeverity,
    IssueCategory,
    FlowTrace,
)


# Create test app and client
@pytest.fixture
def mock_verification_service():
    """Create a mock verification service."""
    with patch('src.api.verification_api.verification_service') as mock:
        yield mock


@pytest.fixture
def test_client(mock_verification_service):
    """Create a test client with mocked services."""
    from src.api.verification_api import router

    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


# =============================================================================
# US1: Protocol-Specific Reachability API Tests (T011)
# =============================================================================

class TestProtocolReachabilityAPI:
    """API tests for POST /verification/reachability/protocol endpoint."""

    def test_protocol_reachability_icmp_success(self, test_client, mock_verification_service):
        """Test ICMP protocol reachability returns success."""
        # Arrange
        mock_result = VerificationResult(
            query_id="q_123456",
            query_type="reachability",
            executed_at=datetime.utcnow(),
            parameters={
                "snapshot": "test_snapshot",
                "src_node": "router1",
                "dst_ip": "10.0.0.1",
                "protocol": "ICMP"
            },
            status="SUCCESS",
            execution_time_ms=100,
            flow_traces=[]
        )
        mock_verification_service.verify_reachability_with_protocol.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/reachability/protocol",
            json={
                "snapshot": "test_snapshot",
                "src_node": "router1",
                "dst_ip": "10.0.0.1",
                "protocol": "ICMP"
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "SUCCESS"
        assert data["query_type"] == "reachability"

    def test_protocol_reachability_tcp_with_port(self, test_client, mock_verification_service):
        """Test TCP reachability with destination port."""
        # Arrange
        mock_result = VerificationResult(
            query_id="q_123456",
            query_type="reachability",
            executed_at=datetime.utcnow(),
            parameters={
                "snapshot": "test_snapshot",
                "src_node": "router1",
                "dst_ip": "10.0.0.1",
                "protocol": "TCP",
                "dst_port": 443
            },
            status="SUCCESS",
            execution_time_ms=150,
            flow_traces=[]
        )
        mock_verification_service.verify_reachability_with_protocol.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/reachability/protocol",
            json={
                "snapshot": "test_snapshot",
                "src_node": "router1",
                "dst_ip": "10.0.0.1",
                "protocol": "TCP",
                "dst_port": 443
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["parameters"]["protocol"] == "TCP"
        assert data["parameters"]["dst_port"] == 443

    def test_protocol_reachability_missing_required_fields(self, test_client, mock_verification_service):
        """Test validation error when required fields are missing."""
        # Act
        response = test_client.post(
            "/verification/reachability/protocol",
            json={
                "snapshot": "test_snapshot"
                # Missing src_node and dst_ip
            }
        )

        # Assert
        assert response.status_code == 422  # Validation error


# =============================================================================
# US2: Bulk Reachability API Tests (T020)
# =============================================================================

class TestBulkReachabilityAPI:
    """API tests for POST /verification/bulk-reachability endpoint."""

    def test_bulk_reachability_success(self, test_client, mock_verification_service):
        """Test bulk reachability returns all node results."""
        # Arrange
        mock_result = BulkReachabilityResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            dst_ip="8.8.8.8",
            protocol="ICMP",
            total_nodes=3,
            reachable_count=2,
            unreachable_count=1,
            error_count=0,
            execution_time_ms=500,
            results=[
                NodeReachabilityResult(
                    node="router1",
                    status=ReachabilityStatus.REACHABLE,
                    disposition="ACCEPTED"
                ),
                NodeReachabilityResult(
                    node="router2",
                    status=ReachabilityStatus.REACHABLE,
                    disposition="ACCEPTED"
                ),
                NodeReachabilityResult(
                    node="router3",
                    status=ReachabilityStatus.UNREACHABLE,
                    disposition="DENIED",
                    failure_reason="ACL_DENIED"
                )
            ]
        )
        mock_verification_service.verify_bulk_reachability.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/bulk-reachability",
            json={
                "snapshot": "test_snapshot",
                "dst_ip": "8.8.8.8",
                "protocol": "ICMP"
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["total_nodes"] == 3
        assert data["reachable_count"] == 2
        assert data["unreachable_count"] == 1
        assert len(data["results"]) == 3

    def test_bulk_reachability_with_max_parallel(self, test_client, mock_verification_service):
        """Test bulk reachability with custom max_parallel."""
        # Arrange
        mock_result = BulkReachabilityResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            dst_ip="8.8.8.8",
            total_nodes=0,
            reachable_count=0,
            unreachable_count=0,
            error_count=0,
            execution_time_ms=100,
            results=[]
        )
        mock_verification_service.verify_bulk_reachability.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/bulk-reachability",
            json={
                "snapshot": "test_snapshot",
                "dst_ip": "8.8.8.8",
                "max_parallel": 5
            }
        )

        # Assert
        assert response.status_code == 200
        # Verify the service was called with max_parallel
        call_kwargs = mock_verification_service.verify_bulk_reachability.call_args
        assert call_kwargs.kwargs.get("max_parallel") == 5


# =============================================================================
# US3: ACL Unreachable Detection API Tests (T031)
# =============================================================================

class TestACLUnreachableAPI:
    """API tests for POST /verification/acl-unreachable endpoint."""

    def test_acl_unreachable_detection_with_results(self, test_client, mock_verification_service):
        """Test ACL unreachable detection returns shadowed rules."""
        # Arrange
        mock_result = ACLUnreachableRuleResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            total_rules_analyzed=10,
            unreachable_count=2,
            execution_time_ms=200,
            shadowed_rules=[
                ShadowedRule(
                    node="firewall1",
                    filter_name="ACL_WAN",
                    line_index=10,
                    line_content="permit tcp any any eq 80",
                    blocking_line_index=5,
                    blocking_line_content="deny ip any any",
                    different_action=True
                ),
                ShadowedRule(
                    node="firewall1",
                    filter_name="ACL_WAN",
                    line_index=15,
                    line_content="permit tcp any any eq 443",
                    blocking_line_index=5,
                    blocking_line_content="deny ip any any",
                    different_action=True
                )
            ]
        )
        mock_verification_service.detect_acl_unreachable_rules.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/acl-unreachable",
            json={
                "snapshot": "test_snapshot",
                "filter_pattern": "/.*/"
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["total_rules_analyzed"] == 10
        assert data["unreachable_count"] == 2
        assert len(data["shadowed_rules"]) == 2
        assert data["shadowed_rules"][0]["node"] == "firewall1"

    def test_acl_unreachable_no_shadowed_rules(self, test_client, mock_verification_service):
        """Test ACL unreachable detection with clean config."""
        # Arrange
        mock_result = ACLUnreachableRuleResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            total_rules_analyzed=10,
            unreachable_count=0,
            execution_time_ms=150,
            shadowed_rules=[]
        )
        mock_verification_service.detect_acl_unreachable_rules.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/acl-unreachable",
            json={
                "snapshot": "test_snapshot"
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["unreachable_count"] == 0
        assert data["shadowed_rules"] == []


# =============================================================================
# US4: Failure Simulation API Tests (T040)
# =============================================================================

class TestFailureSimulationAPI:
    """API tests for POST /verification/failure-simulation endpoint."""

    def test_failure_simulation_with_alternate_path(self, test_client, mock_verification_service):
        """Test failure simulation when alternate path exists."""
        # Arrange
        mock_result = FailureSimulationResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            failed_components=["router2"],
            original_path_exists=True,
            alternate_path_exists=True,
            is_spof=False,
            execution_time_ms=300
        )
        mock_verification_service.simulate_failure.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/failure-simulation",
            json={
                "snapshot": "test_snapshot",
                "src_node": "router1",
                "dst_ip": "10.0.0.1",
                "failed_nodes": ["router2"]
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["is_spof"] is False
        assert data["alternate_path_exists"] is True
        assert "router2" in data["failed_components"]

    def test_failure_simulation_spof_detected(self, test_client, mock_verification_service):
        """Test failure simulation detecting SPOF."""
        # Arrange
        mock_result = FailureSimulationResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            failed_components=["core_router"],
            original_path_exists=True,
            alternate_path_exists=False,
            is_spof=True,
            execution_time_ms=300
        )
        mock_verification_service.simulate_failure.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/failure-simulation",
            json={
                "snapshot": "test_snapshot",
                "src_node": "router1",
                "dst_ip": "10.0.0.1",
                "failed_nodes": ["core_router"]
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["is_spof"] is True
        assert data["alternate_path_exists"] is False

    def test_failure_simulation_no_failure_specified(self, test_client, mock_verification_service):
        """Test validation error when no failure components specified."""
        # Act
        response = test_client.post(
            "/verification/failure-simulation",
            json={
                "snapshot": "test_snapshot",
                "src_node": "router1",
                "dst_ip": "10.0.0.1"
                # Missing both failed_nodes and failed_interfaces
            }
        )

        # Assert
        assert response.status_code == 400
        assert "At least one" in response.json()["detail"]

    def test_failure_simulation_with_interface_failure(self, test_client, mock_verification_service):
        """Test failure simulation with interface failures."""
        # Arrange
        mock_result = FailureSimulationResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            failed_components=["router2:GigabitEthernet0/0"],
            original_path_exists=True,
            alternate_path_exists=True,
            is_spof=False,
            execution_time_ms=250
        )
        mock_verification_service.simulate_failure.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/failure-simulation",
            json={
                "snapshot": "test_snapshot",
                "src_node": "router1",
                "dst_ip": "10.0.0.1",
                "failed_interfaces": ["router2:GigabitEthernet0/0"]
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert "router2:GigabitEthernet0/0" in data["failed_components"]


# =============================================================================
# US5: ACL Diff API Tests (T050)
# =============================================================================

class TestACLDiffAPI:
    """API tests for POST /verification/acl-diff endpoint."""

    def test_acl_diff_no_changes(self, test_client, mock_verification_service):
        """Test ACL diff when no behavior changes exist."""
        # Arrange
        mock_result = ACLDiffResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            snapshot_before="snapshot_v1",
            snapshot_after="snapshot_v2",
            total_changes=0,
            permit_to_deny=0,
            deny_to_permit=0,
            execution_time_ms=400,
            changes=[]
        )
        mock_verification_service.compare_acl_behavior.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/acl-diff",
            json={
                "snapshot_before": "snapshot_v1",
                "snapshot_after": "snapshot_v2"
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["total_changes"] == 0
        assert data["snapshot_before"] == "snapshot_v1"
        assert data["snapshot_after"] == "snapshot_v2"

    def test_acl_diff_with_changes(self, test_client, mock_verification_service):
        """Test ACL diff with behavior changes detected."""
        # Arrange
        mock_result = ACLDiffResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            snapshot_before="snapshot_v1",
            snapshot_after="snapshot_v2",
            total_changes=2,
            permit_to_deny=1,
            deny_to_permit=1,
            execution_time_ms=500,
            changes=[
                ACLBehaviorChange(
                    traffic_pattern="{'srcIps': '10.0.0.0/8', 'dstPorts': '80'}",
                    action_before=ACLAction.PERMIT,
                    action_after=ACLAction.DENY,
                    filter_name="ACL_WAN"
                ),
                ACLBehaviorChange(
                    traffic_pattern="{'srcIps': '192.168.0.0/16', 'dstPorts': '443'}",
                    action_before=ACLAction.DENY,
                    action_after=ACLAction.PERMIT,
                    filter_name="ACL_WAN"
                )
            ]
        )
        mock_verification_service.compare_acl_behavior.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/acl-diff",
            json={
                "snapshot_before": "snapshot_v1",
                "snapshot_after": "snapshot_v2"
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["total_changes"] == 2
        assert data["permit_to_deny"] == 1
        assert data["deny_to_permit"] == 1
        assert len(data["changes"]) == 2


# =============================================================================
# US6: Config Validation API Tests (T058)
# =============================================================================

class TestConfigValidationAPI:
    """API tests for POST /verification/config-validation endpoint."""

    def test_config_validation_clean_config(self, test_client, mock_verification_service):
        """Test config validation with no issues found."""
        # Arrange
        mock_result = ConfigValidationResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            total_issues=0,
            error_count=0,
            warning_count=0,
            info_count=0,
            execution_time_ms=200,
            issues=[]
        )
        mock_verification_service.validate_config.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/config-validation",
            json={
                "snapshot": "test_snapshot"
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["total_issues"] == 0
        assert data["error_count"] == 0
        assert data["warning_count"] == 0
        assert data["info_count"] == 0

    def test_config_validation_with_issues(self, test_client, mock_verification_service):
        """Test config validation with various issues found."""
        # Arrange
        mock_result = ConfigValidationResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            total_issues=3,
            error_count=1,
            warning_count=1,
            info_count=1,
            execution_time_ms=350,
            issues=[
                ConfigIssue(
                    severity=IssueSeverity.ERROR,
                    category=IssueCategory.UNDEFINED_REF,
                    node="firewall1",
                    filename="firewall1/config.cfg",
                    message="Undefined reference: ACL_MISSING",
                    suggestion="Define the ACL_MISSING access list"
                ),
                ConfigIssue(
                    severity=IssueSeverity.WARNING,
                    category=IssueCategory.PARSE,
                    node="router1",
                    filename="router1/config.cfg",
                    line_number=100,
                    message="Unknown command: xyz"
                ),
                ConfigIssue(
                    severity=IssueSeverity.INFO,
                    category=IssueCategory.UNUSED,
                    node="router2",
                    filename="router2/config.cfg",
                    message="Unused structure: OLD_ACL"
                )
            ]
        )
        mock_verification_service.validate_config.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/config-validation",
            json={
                "snapshot": "test_snapshot"
            }
        )

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["total_issues"] == 3
        assert data["error_count"] == 1
        assert data["warning_count"] == 1
        assert data["info_count"] == 1
        assert len(data["issues"]) == 3

    def test_config_validation_with_specific_types(self, test_client, mock_verification_service):
        """Test config validation with specific validation types."""
        # Arrange
        mock_result = ConfigValidationResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            total_issues=0,
            error_count=0,
            warning_count=0,
            info_count=0,
            execution_time_ms=100,
            issues=[]
        )
        mock_verification_service.validate_config.return_value = mock_result

        # Act
        response = test_client.post(
            "/verification/config-validation",
            json={
                "snapshot": "test_snapshot",
                "validation_types": ["PARSE", "UNDEFINED_REF"]
            }
        )

        # Assert
        assert response.status_code == 200
        # Verify the service was called with specific validation types
        call_kwargs = mock_verification_service.validate_config.call_args
        assert call_kwargs.kwargs.get("validation_types") is not None


# =============================================================================
# Export API Tests
# =============================================================================

class TestExportAPI:
    """API tests for GET /verification/export endpoint."""

    def test_export_json_success(self, test_client, mock_verification_service):
        """Test JSON export of cached result."""
        # Arrange
        mock_result = ConfigValidationResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            total_issues=0,
            error_count=0,
            warning_count=0,
            info_count=0,
            execution_time_ms=100,
            issues=[]
        )
        mock_verification_service.get_cached_result.return_value = mock_result
        mock_verification_service.export_result_json.return_value = '{"query_id": "q_123456"}'

        # Act
        response = test_client.get("/verification/export?result_id=q_123456&format=json")

        # Assert
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"

    def test_export_csv_success(self, test_client, mock_verification_service):
        """Test CSV export of cached result."""
        # Arrange
        mock_result = ConfigValidationResult(
            query_id="q_123456",
            executed_at=datetime.utcnow(),
            total_issues=0,
            error_count=0,
            warning_count=0,
            info_count=0,
            execution_time_ms=100,
            issues=[]
        )
        mock_verification_service.get_cached_result.return_value = mock_result
        mock_verification_service.export_result_csv.return_value = "header1,header2\nvalue1,value2"

        # Act
        response = test_client.get("/verification/export?result_id=q_123456&format=csv")

        # Assert
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/csv; charset=utf-8"

    def test_export_not_found(self, test_client, mock_verification_service):
        """Test export returns 404 when result not found."""
        # Arrange
        mock_verification_service.get_cached_result.return_value = None

        # Act
        response = test_client.get("/verification/export?result_id=nonexistent")

        # Assert
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
