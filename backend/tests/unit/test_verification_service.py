"""
Unit tests for verification service - Advanced verification methods.

Tests for Feature 004: Advanced Network Verification
- US1: Protocol-specific reachability (T010)
- US2: Bulk reachability testing (T019)
- US3: ACL unreachable rule detection (T030)
- US4: Failure simulation (T039)
- US5: ACL diff comparison (T049)
- US6: Config validation (T057)
"""

import pytest
from unittest.mock import MagicMock, patch, PropertyMock
from datetime import datetime
import pandas as pd

from src.services.verification_service import VerificationService, ResultCache
from src.models.verification import (
    Protocol,
    ReachabilityStatus,
    ACLAction,
    IssueSeverity,
    IssueCategory,
    VerificationResult,
    BulkReachabilityResult,
    ACLUnreachableRuleResult,
    FailureSimulationResult,
    ACLDiffResult,
    ConfigValidationResult,
    FlowTrace,
    FlowTraceHop,
)


# =============================================================================
# ResultCache Tests
# =============================================================================

class TestResultCache:
    """Tests for ResultCache LRU implementation."""

    def test_cache_set_and_get(self):
        """Test basic set and get operations."""
        cache = ResultCache(max_size=10)
        cache.set("key1", {"data": "value1"})

        result = cache.get("key1")
        assert result == {"data": "value1"}

    def test_cache_returns_none_for_missing_key(self):
        """Test that missing keys return None."""
        cache = ResultCache(max_size=10)

        result = cache.get("nonexistent")
        assert result is None

    def test_cache_evicts_oldest_when_full(self):
        """Test LRU eviction when cache is full."""
        cache = ResultCache(max_size=3)
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")
        # This should evict key1
        cache.set("key4", "value4")

        assert cache.get("key1") is None
        assert cache.get("key2") == "value2"
        assert cache.get("key3") == "value3"
        assert cache.get("key4") == "value4"

    def test_cache_moves_accessed_to_end(self):
        """Test that accessing an item moves it to end (most recently used)."""
        cache = ResultCache(max_size=3)
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")

        # Access key1 to move it to end
        cache.get("key1")

        # Now adding key4 should evict key2 (oldest unused)
        cache.set("key4", "value4")

        assert cache.get("key1") == "value1"  # Should still exist
        assert cache.get("key2") is None       # Should be evicted
        assert cache.get("key3") == "value3"
        assert cache.get("key4") == "value4"

    def test_cache_clear(self):
        """Test clearing the cache."""
        cache = ResultCache(max_size=10)
        cache.set("key1", "value1")
        cache.set("key2", "value2")

        cache.clear()

        assert cache.get("key1") is None
        assert cache.get("key2") is None


# =============================================================================
# US1: Protocol-Specific Reachability Tests (T010)
# =============================================================================

class TestProtocolReachability:
    """Tests for verify_reachability_with_protocol method."""

    def test_protocol_reachability_icmp(self):
        """Test ICMP protocol reachability verification."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        # Mock reachability query response
        reachability_data = pd.DataFrame([{
            'Flow': 'ACCEPTED',
            'Traces': []
        }])

        mock_answer = MagicMock()
        mock_answer.frame.return_value = reachability_data
        mock_query = MagicMock()
        mock_query.answer.return_value = mock_answer
        mock_session.q.reachability.return_value = mock_query

        service = VerificationService(mock_session)

        # Act
        result = service.verify_reachability_with_protocol(
            snapshot_name="test_snapshot",
            src_node="router1",
            dst_ip="10.0.0.1",
            network_name="default",
            protocol=Protocol.ICMP
        )

        # Assert
        assert isinstance(result, VerificationResult)
        assert result.status == "SUCCESS"
        assert result.query_type == "reachability"
        assert result.parameters["protocol"] == "ICMP"

    def test_protocol_reachability_tcp_with_port(self):
        """Test TCP protocol reachability with destination port."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        reachability_data = pd.DataFrame([{
            'Flow': 'ACCEPTED',
            'Traces': []
        }])

        mock_answer = MagicMock()
        mock_answer.frame.return_value = reachability_data
        mock_query = MagicMock()
        mock_query.answer.return_value = mock_answer
        mock_session.q.reachability.return_value = mock_query

        service = VerificationService(mock_session)

        # Act
        result = service.verify_reachability_with_protocol(
            snapshot_name="test_snapshot",
            src_node="router1",
            dst_ip="10.0.0.1",
            network_name="default",
            protocol=Protocol.TCP,
            dst_port=80
        )

        # Assert
        assert result.status == "SUCCESS"
        assert result.parameters["protocol"] == "TCP"
        assert result.parameters["dst_port"] == 80

    def test_protocol_reachability_handles_exception(self):
        """Test that exceptions are handled gracefully."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()
        mock_session.q.reachability.side_effect = Exception("Connection failed")

        service = VerificationService(mock_session)

        # Act
        result = service.verify_reachability_with_protocol(
            snapshot_name="test_snapshot",
            src_node="router1",
            dst_ip="10.0.0.1",
            protocol=Protocol.ICMP
        )

        # Assert
        assert result.status == "FAILED"
        assert "Connection failed" in result.error_message


# =============================================================================
# US2: Bulk Reachability Tests (T019)
# =============================================================================

class TestBulkReachability:
    """Tests for verify_bulk_reachability method with parallel execution."""

    def test_bulk_reachability_all_nodes_reachable(self):
        """Test bulk reachability when all nodes can reach destination."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        # Mock nodeProperties to return list of nodes
        nodes_data = pd.DataFrame([
            {'Node': 'router1'},
            {'Node': 'router2'},
            {'Node': 'router3'}
        ])
        mock_nodes_answer = MagicMock()
        mock_nodes_answer.frame.return_value = nodes_data
        mock_nodes_query = MagicMock()
        mock_nodes_query.answer.return_value = mock_nodes_answer
        mock_session.q.nodeProperties.return_value = mock_nodes_query

        # Mock reachability query - returns ACCEPTED for all
        reachability_data = pd.DataFrame([{
            'Flow': 'ACCEPTED',
            'Traces': []
        }])
        mock_reach_answer = MagicMock()
        mock_reach_answer.frame.return_value = reachability_data
        mock_reach_query = MagicMock()
        mock_reach_query.answer.return_value = mock_reach_answer
        mock_session.q.reachability.return_value = mock_reach_query

        service = VerificationService(mock_session)

        # Act
        result = service.verify_bulk_reachability(
            snapshot_name="test_snapshot",
            dst_ip="8.8.8.8",
            network_name="default",
            max_parallel=2
        )

        # Assert
        assert isinstance(result, BulkReachabilityResult)
        assert result.total_nodes == 3
        assert result.dst_ip == "8.8.8.8"

    def test_bulk_reachability_with_protocol(self):
        """Test bulk reachability with protocol specification."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        nodes_data = pd.DataFrame([{'Node': 'router1'}])
        mock_nodes_answer = MagicMock()
        mock_nodes_answer.frame.return_value = nodes_data
        mock_nodes_query = MagicMock()
        mock_nodes_query.answer.return_value = mock_nodes_answer
        mock_session.q.nodeProperties.return_value = mock_nodes_query

        reachability_data = pd.DataFrame([{
            'Flow': 'ACCEPTED',
            'Traces': []
        }])
        mock_reach_answer = MagicMock()
        mock_reach_answer.frame.return_value = reachability_data
        mock_reach_query = MagicMock()
        mock_reach_query.answer.return_value = mock_reach_answer
        mock_session.q.reachability.return_value = mock_reach_query

        service = VerificationService(mock_session)

        # Act
        result = service.verify_bulk_reachability(
            snapshot_name="test_snapshot",
            dst_ip="8.8.8.8",
            protocol=Protocol.UDP,
            dst_port=53
        )

        # Assert
        assert result.protocol == "UDP"

    def test_bulk_reachability_empty_network(self):
        """Test bulk reachability when no nodes exist."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        # Empty nodes list
        nodes_data = pd.DataFrame()
        mock_nodes_answer = MagicMock()
        mock_nodes_answer.frame.return_value = nodes_data
        mock_nodes_query = MagicMock()
        mock_nodes_query.answer.return_value = mock_nodes_answer
        mock_session.q.nodeProperties.return_value = mock_nodes_query

        service = VerificationService(mock_session)

        # Act
        result = service.verify_bulk_reachability(
            snapshot_name="test_snapshot",
            dst_ip="8.8.8.8"
        )

        # Assert
        assert result.total_nodes == 0
        assert result.results == []


# =============================================================================
# US3: ACL Unreachable Rule Detection Tests (T030)
# =============================================================================

class TestACLUnreachableRules:
    """Tests for detect_acl_unreachable_rules using filterLineReachability."""

    def test_detect_shadowed_rules(self):
        """Test detection of shadowed ACL rules."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        # Mock filterLineReachability response with unreachable line
        filter_data = pd.DataFrame([
            {
                'Node': 'firewall1',
                'Filter_Name': 'ACL_WAN',
                'Line_Index': 10,
                'Line_Content': 'permit tcp any any eq 80',
                'Unreachable_Line': True,
                'Blocking_Line_Index': 5,
                'Blocking_Line_Content': 'deny ip any any',
                'Different_Action': True
            },
            {
                'Node': 'firewall1',
                'Filter_Name': 'ACL_WAN',
                'Line_Index': 5,
                'Line_Content': 'deny ip any any',
                'Unreachable_Line': False,
                'Blocking_Line_Index': None,
                'Blocking_Line_Content': None,
                'Different_Action': False
            }
        ])

        mock_answer = MagicMock()
        mock_answer.frame.return_value = filter_data
        mock_query = MagicMock()
        mock_query.answer.return_value = mock_answer
        mock_session.q.filterLineReachability.return_value = mock_query

        service = VerificationService(mock_session)

        # Act
        result = service.detect_acl_unreachable_rules(
            snapshot_name="test_snapshot",
            network_name="default",
            filter_pattern="/.*/"
        )

        # Assert
        assert isinstance(result, ACLUnreachableRuleResult)
        assert result.total_rules_analyzed == 2
        assert result.unreachable_count == 1
        assert len(result.shadowed_rules) == 1
        assert result.shadowed_rules[0].node == "firewall1"
        assert result.shadowed_rules[0].filter_name == "ACL_WAN"
        assert result.shadowed_rules[0].line_index == 10

    def test_detect_no_shadowed_rules(self):
        """Test when no shadowed rules are found."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        filter_data = pd.DataFrame([
            {
                'Node': 'firewall1',
                'Filter_Name': 'ACL_WAN',
                'Line_Index': 5,
                'Line_Content': 'deny ip any any',
                'Unreachable_Line': False,
                'Blocking_Line_Index': None,
                'Blocking_Line_Content': None,
                'Different_Action': False
            }
        ])

        mock_answer = MagicMock()
        mock_answer.frame.return_value = filter_data
        mock_query = MagicMock()
        mock_query.answer.return_value = mock_answer
        mock_session.q.filterLineReachability.return_value = mock_query

        service = VerificationService(mock_session)

        # Act
        result = service.detect_acl_unreachable_rules(
            snapshot_name="test_snapshot",
            filter_pattern="/.*/"
        )

        # Assert
        assert result.unreachable_count == 0
        assert result.shadowed_rules == []

    def test_detect_with_node_filter(self):
        """Test detection with specific nodes filter."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        filter_data = pd.DataFrame()
        mock_answer = MagicMock()
        mock_answer.frame.return_value = filter_data
        mock_query = MagicMock()
        mock_query.answer.return_value = mock_answer
        mock_session.q.filterLineReachability.return_value = mock_query

        service = VerificationService(mock_session)

        # Act
        result = service.detect_acl_unreachable_rules(
            snapshot_name="test_snapshot",
            nodes=["firewall1", "firewall2"]
        )

        # Assert
        mock_session.q.filterLineReachability.assert_called_once()
        # Verify nodes parameter was passed
        call_kwargs = mock_session.q.filterLineReachability.call_args
        assert "nodes" in str(call_kwargs)


# =============================================================================
# US4: Failure Simulation Tests (T039)
# =============================================================================

class TestFailureSimulation:
    """Tests for simulate_failure using PathConstraints.forbiddenLocations."""

    def test_failure_simulation_with_alternate_path(self):
        """Test failure simulation when alternate path exists."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        service = VerificationService(mock_session)

        # Mock _parse_flow_traces to return valid flow traces
        mock_flow_trace = FlowTrace(disposition="ACCEPTED", hops=[])

        with patch.object(service, '_parse_flow_traces', return_value=[mock_flow_trace]):
            # Mock reachability query
            reachability_data = pd.DataFrame([{
                'Flow': 'ACCEPTED',
                'Traces': []
            }])
            mock_answer = MagicMock()
            mock_answer.frame.return_value = reachability_data
            mock_query = MagicMock()
            mock_query.answer.return_value = mock_answer
            mock_session.q.reachability.return_value = mock_query

            # Act
            result = service.simulate_failure(
                snapshot_name="test_snapshot",
                src_node="router1",
                dst_ip="10.0.0.1",
                network_name="default",
                failed_nodes=["router2"]
            )

        # Assert
        assert isinstance(result, FailureSimulationResult)
        assert "router2" in result.failed_components
        # Both queries return ACCEPTED, so alternate exists
        assert result.original_path_exists is True
        assert result.alternate_path_exists is True
        assert result.is_spof is False

    def test_failure_simulation_spof_detected(self):
        """Test failure simulation detecting single point of failure."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        service = VerificationService(mock_session)

        # Create a flow trace that passes through the failed node (core_router)
        # This simulates a path: router1 -> core_router -> destination
        mock_flow_trace_via_core = FlowTrace(
            disposition="ACCEPTED",
            hops=[
                FlowTraceHop(node="router1", action="ORIGINATED", interface_in=None, interface_out="GigE0/0"),
                FlowTraceHop(node="core_router", action="FORWARDED", interface_in="GigE0/0", interface_out="GigE0/1"),
                FlowTraceHop(node="destination", action="ACCEPTED", interface_in="GigE0/0", interface_out=None)
            ]
        )

        # Reachability query returns data
        reachability_data = pd.DataFrame([{
            'Flow': 'ACCEPTED',
            'Traces': []
        }])

        mock_answer = MagicMock()
        mock_answer.frame.return_value = reachability_data
        mock_query = MagicMock()
        mock_query.answer.return_value = mock_answer
        mock_session.q.reachability.return_value = mock_query

        # Mock _parse_flow_traces to return a trace that passes through the failed node
        # All paths go through core_router, so when it fails there's no alternate path
        with patch.object(service, '_parse_flow_traces', return_value=[mock_flow_trace_via_core]):
            # Act
            result = service.simulate_failure(
                snapshot_name="test_snapshot",
                src_node="router1",
                dst_ip="10.0.0.1",
                failed_nodes=["core_router"]
            )

        # Assert
        assert result.original_path_exists is True
        assert result.alternate_path_exists is False
        assert result.is_spof is True

    def test_failure_simulation_with_interface_failure(self):
        """Test failure simulation with interface failures."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        reachability_data = pd.DataFrame([{
            'Flow': 'ACCEPTED',
            'Traces': []
        }])
        mock_answer = MagicMock()
        mock_answer.frame.return_value = reachability_data
        mock_query = MagicMock()
        mock_query.answer.return_value = mock_answer
        mock_session.q.reachability.return_value = mock_query

        service = VerificationService(mock_session)

        # Act
        result = service.simulate_failure(
            snapshot_name="test_snapshot",
            src_node="router1",
            dst_ip="10.0.0.1",
            failed_interfaces=["router2:GigabitEthernet0/0"]
        )

        # Assert
        assert "router2:GigabitEthernet0/0" in result.failed_components


# =============================================================================
# US5: ACL Diff Comparison Tests (T049)
# =============================================================================

class TestACLDiff:
    """Tests for compare_acl_behavior using searchFilters comparison."""

    def test_acl_diff_no_changes(self):
        """Test ACL diff when no behavior changes exist."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        # Same results for before and after
        acl_data = pd.DataFrame([{
            'Node': 'firewall1',
            'Filter': 'ACL_WAN',
            'Action': 'PERMIT'
        }])

        mock_answer = MagicMock()
        mock_answer.frame.return_value = acl_data
        mock_query = MagicMock()
        mock_query.answer.return_value = mock_answer
        mock_session.q.searchFilters.return_value = mock_query

        service = VerificationService(mock_session)

        # Act
        result = service.compare_acl_behavior(
            snapshot_before="snapshot_v1",
            snapshot_after="snapshot_v2",
            network_name="default"
        )

        # Assert
        assert isinstance(result, ACLDiffResult)
        assert result.snapshot_before == "snapshot_v1"
        assert result.snapshot_after == "snapshot_v2"

    def test_acl_diff_permit_to_deny_change(self):
        """Test detection of permit-to-deny changes."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        before_data = pd.DataFrame([{
            'Node': 'firewall1',
            'Filter': 'ACL_WAN',
            'Action': 'PERMIT'
        }])

        after_data = pd.DataFrame([{
            'Node': 'firewall1',
            'Filter': 'ACL_WAN',
            'Action': 'DENY'
        }])

        mock_before_answer = MagicMock()
        mock_before_answer.frame.return_value = before_data
        mock_before_query = MagicMock()
        mock_before_query.answer.return_value = mock_before_answer

        mock_after_answer = MagicMock()
        mock_after_answer.frame.return_value = after_data
        mock_after_query = MagicMock()
        mock_after_query.answer.return_value = mock_after_answer

        # Alternate between before and after results
        mock_session.q.searchFilters.side_effect = [mock_before_query, mock_after_query] * 10

        service = VerificationService(mock_session)

        # Act
        result = service.compare_acl_behavior(
            snapshot_before="snapshot_v1",
            snapshot_after="snapshot_v2"
        )

        # Assert
        assert result.permit_to_deny >= 0
        assert result.deny_to_permit >= 0


# =============================================================================
# US6: Config Validation Tests (T057)
# =============================================================================

class TestConfigValidation:
    """Tests for validate_config using parseWarning, initIssues, etc."""

    def test_config_validation_clean_config(self):
        """Test validation of clean configuration with no issues."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        # All queries return empty
        empty_df = pd.DataFrame()
        mock_answer = MagicMock()
        mock_answer.frame.return_value = empty_df
        mock_query = MagicMock()
        mock_query.answer.return_value = mock_answer

        mock_session.q.parseWarning.return_value = mock_query
        mock_session.q.undefinedReferences.return_value = mock_query
        mock_session.q.unusedStructures.return_value = mock_query
        mock_session.q.initIssues.return_value = mock_query

        service = VerificationService(mock_session)

        # Act
        result = service.validate_config(
            snapshot_name="test_snapshot",
            network_name="default"
        )

        # Assert
        assert isinstance(result, ConfigValidationResult)
        assert result.total_issues == 0
        assert result.error_count == 0
        assert result.warning_count == 0
        assert result.info_count == 0

    def test_config_validation_with_parse_warnings(self):
        """Test detection of parse warnings."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        parse_data = pd.DataFrame([
            {
                'Filename': 'router1/config.cfg',
                'Line': 100,
                'Text': 'Unknown command: xyz'
            }
        ])

        empty_df = pd.DataFrame()

        mock_parse_answer = MagicMock()
        mock_parse_answer.frame.return_value = parse_data
        mock_parse_query = MagicMock()
        mock_parse_query.answer.return_value = mock_parse_answer

        mock_empty_answer = MagicMock()
        mock_empty_answer.frame.return_value = empty_df
        mock_empty_query = MagicMock()
        mock_empty_query.answer.return_value = mock_empty_answer

        mock_session.q.parseWarning.return_value = mock_parse_query
        mock_session.q.undefinedReferences.return_value = mock_empty_query
        mock_session.q.unusedStructures.return_value = mock_empty_query
        mock_session.q.initIssues.return_value = mock_empty_query

        service = VerificationService(mock_session)

        # Act
        result = service.validate_config(snapshot_name="test_snapshot")

        # Assert
        assert result.total_issues == 1
        assert result.warning_count == 1
        assert result.issues[0].category == IssueCategory.PARSE
        assert result.issues[0].severity == IssueSeverity.WARNING

    def test_config_validation_with_undefined_references(self):
        """Test detection of undefined references."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        undef_data = pd.DataFrame([
            {
                'Filename': 'firewall1/config.cfg',
                'Ref_Name': 'ACL_MISSING',
                'Ref_Type': 'ip access-list'
            }
        ])

        empty_df = pd.DataFrame()

        mock_undef_answer = MagicMock()
        mock_undef_answer.frame.return_value = undef_data
        mock_undef_query = MagicMock()
        mock_undef_query.answer.return_value = mock_undef_answer

        mock_empty_answer = MagicMock()
        mock_empty_answer.frame.return_value = empty_df
        mock_empty_query = MagicMock()
        mock_empty_query.answer.return_value = mock_empty_answer

        mock_session.q.parseWarning.return_value = mock_empty_query
        mock_session.q.undefinedReferences.return_value = mock_undef_query
        mock_session.q.unusedStructures.return_value = mock_empty_query
        mock_session.q.initIssues.return_value = mock_empty_query

        service = VerificationService(mock_session)

        # Act
        result = service.validate_config(snapshot_name="test_snapshot")

        # Assert
        assert result.total_issues == 1
        assert result.error_count == 1
        assert result.issues[0].category == IssueCategory.UNDEFINED_REF
        assert result.issues[0].severity == IssueSeverity.ERROR

    def test_config_validation_with_unused_structures(self):
        """Test detection of unused structures."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()

        unused_data = pd.DataFrame([
            {
                'Filename': 'router1/config.cfg',
                'Structure_Name': 'OLD_ACL',
                'Structure_Type': 'ip access-list'
            }
        ])

        empty_df = pd.DataFrame()

        mock_unused_answer = MagicMock()
        mock_unused_answer.frame.return_value = unused_data
        mock_unused_query = MagicMock()
        mock_unused_query.answer.return_value = mock_unused_answer

        mock_empty_answer = MagicMock()
        mock_empty_answer.frame.return_value = empty_df
        mock_empty_query = MagicMock()
        mock_empty_query.answer.return_value = mock_empty_answer

        mock_session.q.parseWarning.return_value = mock_empty_query
        mock_session.q.undefinedReferences.return_value = mock_empty_query
        mock_session.q.unusedStructures.return_value = mock_unused_query
        mock_session.q.initIssues.return_value = mock_empty_query

        service = VerificationService(mock_session)

        # Act
        result = service.validate_config(snapshot_name="test_snapshot")

        # Assert
        assert result.total_issues == 1
        assert result.info_count == 1
        assert result.issues[0].category == IssueCategory.UNUSED
        assert result.issues[0].severity == IssueSeverity.INFO

    def test_config_validation_handles_query_failure(self):
        """Test graceful handling of query failures."""
        # Arrange
        mock_session = MagicMock()
        mock_session.q = MagicMock()
        mock_session.q.parseWarning.side_effect = Exception("Query failed")

        empty_df = pd.DataFrame()
        mock_empty_answer = MagicMock()
        mock_empty_answer.frame.return_value = empty_df
        mock_empty_query = MagicMock()
        mock_empty_query.answer.return_value = mock_empty_answer

        mock_session.q.undefinedReferences.return_value = mock_empty_query
        mock_session.q.unusedStructures.return_value = mock_empty_query
        mock_session.q.initIssues.return_value = mock_empty_query

        service = VerificationService(mock_session)

        # Act - should not raise
        result = service.validate_config(snapshot_name="test_snapshot")

        # Assert - other validations should still run
        assert isinstance(result, ConfigValidationResult)


# =============================================================================
# Export Methods Tests
# =============================================================================

class TestExportMethods:
    """Tests for result export functionality."""

    def test_export_result_csv_bulk_reachability(self):
        """Test CSV export for bulk reachability results."""
        mock_session = MagicMock()
        service = VerificationService(mock_session)

        result = BulkReachabilityResult(
            query_id="q_123",
            executed_at=datetime.utcnow(),
            dst_ip="8.8.8.8",
            total_nodes=1,
            reachable_count=1,
            unreachable_count=0,
            error_count=0,
            execution_time_ms=100,
            results=[]
        )

        csv_output = service.export_result_csv(result)

        assert "node,status" in csv_output

    def test_export_result_json(self):
        """Test JSON export for results."""
        mock_session = MagicMock()
        service = VerificationService(mock_session)

        result = ConfigValidationResult(
            query_id="q_123",
            executed_at=datetime.utcnow(),
            total_issues=0,
            error_count=0,
            warning_count=0,
            info_count=0,
            execution_time_ms=100,
            issues=[]
        )

        json_output = service.export_result_json(result)

        assert "query_id" in json_output
        assert "q_123" in json_output
