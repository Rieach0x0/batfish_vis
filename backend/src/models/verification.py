"""
Verification result models for configuration verification queries.

Represents results from Batfish verification queries including
reachability, ACL filtering, and routing table analysis.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


# ============================================================================
# Enums for Advanced Verification (Feature 004)
# ============================================================================

class Protocol(str, Enum):
    """Network protocol types for verification queries."""
    ICMP = "ICMP"
    TCP = "TCP"
    UDP = "UDP"


class ReachabilityStatus(str, Enum):
    """Status of reachability test result."""
    REACHABLE = "REACHABLE"
    UNREACHABLE = "UNREACHABLE"
    ERROR = "ERROR"


class ACLAction(str, Enum):
    """ACL rule action."""
    PERMIT = "PERMIT"
    DENY = "DENY"


class IssueSeverity(str, Enum):
    """Severity level for configuration issues."""
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


class IssueCategory(str, Enum):
    """Category of configuration issue."""
    PARSE = "PARSE"
    UNDEFINED_REF = "UNDEFINED_REF"
    UNUSED = "UNUSED"
    LOGIC = "LOGIC"


class FlowTraceHop(BaseModel):
    """
    Represents a single hop in a flow trace.

    Attributes:
        node: Device hostname
        action: Action taken at this hop (FORWARDED, ACCEPTED, DENIED, etc.)
        interface_in: Ingress interface
        interface_out: Egress interface
    """

    node: str = Field(..., description="Device hostname")
    action: str = Field(..., description="Action taken")
    interface_in: Optional[str] = Field(None, description="Ingress interface")
    interface_out: Optional[str] = Field(None, description="Egress interface")

    class Config:
        json_schema_extra = {
            "example": {
                "node": "router1",
                "action": "FORWARDED",
                "interface_in": "GigabitEthernet0/0",
                "interface_out": "GigabitEthernet0/1"
            }
        }


class FlowTrace(BaseModel):
    """
    Represents a complete flow trace from source to destination.

    Attributes:
        disposition: Final disposition (ACCEPTED, DENIED, NO_ROUTE, etc.)
        hops: Sequence of hops in the flow trace
    """

    disposition: str = Field(..., description="Final flow disposition")
    hops: List[FlowTraceHop] = Field(default_factory=list, description="Flow trace hops")

    class Config:
        json_schema_extra = {
            "example": {
                "disposition": "ACCEPTED",
                "hops": [
                    {
                        "node": "router1",
                        "action": "FORWARDED",
                        "interface_in": "GigabitEthernet0/0",
                        "interface_out": "GigabitEthernet0/1"
                    },
                    {
                        "node": "router2",
                        "action": "ACCEPTED",
                        "interface_in": "GigabitEthernet0/0",
                        "interface_out": None
                    }
                ]
            }
        }


class ACLMatchResult(BaseModel):
    """
    Represents an ACL filter match result.

    Attributes:
        node: Device hostname
        filter_name: ACL/filter name
        action: PERMIT or DENY
        line_number: Line number in ACL
        line_content: ACL line text
    """

    node: str = Field(..., description="Device hostname")
    filter_name: str = Field(..., description="ACL/filter name")
    action: str = Field(..., description="PERMIT or DENY")
    line_number: Optional[int] = Field(None, description="ACL line number")
    line_content: Optional[str] = Field(None, description="ACL line text")

    class Config:
        json_schema_extra = {
            "example": {
                "node": "router1",
                "filter_name": "ACL_WAN",
                "action": "PERMIT",
                "line_number": 10,
                "line_content": "permit ip 192.168.1.0 0.0.0.255 any"
            }
        }


class RouteEntry(BaseModel):
    """
    Represents a routing table entry.

    Attributes:
        node: Device hostname
        network: Destination network prefix
        next_hop: Next hop IP address
        protocol: Routing protocol (STATIC, OSPF, BGP, etc.)
        admin_distance: Administrative distance
        metric: Route metric
        interface: Outgoing interface
    """

    node: str = Field(..., description="Device hostname")
    network: str = Field(..., description="Destination network")
    next_hop: Optional[str] = Field(None, description="Next hop IP")
    protocol: str = Field(..., description="Routing protocol")
    admin_distance: Optional[int] = Field(None, ge=0, le=255, description="Admin distance")
    metric: Optional[int] = Field(None, ge=0, description="Route metric")
    interface: Optional[str] = Field(None, description="Outgoing interface")

    class Config:
        json_schema_extra = {
            "example": {
                "node": "router1",
                "network": "10.0.0.0/8",
                "next_hop": "192.168.1.254",
                "protocol": "OSPF",
                "admin_distance": 110,
                "metric": 20,
                "interface": "GigabitEthernet0/1"
            }
        }


class VerificationResult(BaseModel):
    """
    Represents the result of a verification query.

    Attributes:
        query_id: Unique query identifier
        query_type: Type of query (reachability, acl, routing)
        executed_at: Query execution timestamp
        parameters: Query parameters as dict
        status: Query status (SUCCESS, FAILED, TIMEOUT)
        execution_time_ms: Execution time in milliseconds
        flow_traces: Flow traces for reachability queries
        acl_results: ACL match results for ACL queries
        route_entries: Route entries for routing queries
        error_message: Error message if query failed
    """

    query_id: str = Field(..., description="Unique query ID")
    query_type: str = Field(..., description="Query type (reachability/acl/routing)")
    executed_at: datetime = Field(default_factory=datetime.utcnow, description="Execution timestamp")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Query parameters")
    status: str = Field(..., description="Query status")
    execution_time_ms: int = Field(..., ge=0, description="Execution time in ms")

    # Result fields (one will be populated based on query_type)
    flow_traces: Optional[List[FlowTrace]] = Field(None, description="Reachability flow traces")
    acl_results: Optional[List[ACLMatchResult]] = Field(None, description="ACL match results")
    route_entries: Optional[List[RouteEntry]] = Field(None, description="Routing table entries")

    error_message: Optional[str] = Field(None, description="Error message if failed")

    class Config:
        json_schema_extra = {
            "example": {
                "query_id": "q_1234567890",
                "query_type": "reachability",
                "executed_at": "2025-11-21T10:30:00Z",
                "parameters": {
                    "snapshot": "snapshot1",
                    "src_ip": "192.168.1.10",
                    "dst_ip": "10.0.0.5"
                },
                "status": "SUCCESS",
                "execution_time_ms": 1250,
                "flow_traces": [
                    {
                        "disposition": "ACCEPTED",
                        "hops": []
                    }
                ],
                "error_message": None
            }
        }


# ============================================================================
# Advanced Verification Models (Feature 004)
# ============================================================================

# --- User Story 1: Protocol-Specific Reachability ---

class ProtocolReachabilityRequest(BaseModel):
    """Request model for protocol-specific reachability verification."""

    snapshot: str = Field(..., min_length=1, description="Snapshot name")
    network: str = Field(default="default", description="Network name")
    src_node: str = Field(..., min_length=1, description="Source node hostname")
    dst_ip: str = Field(..., description="Destination IP address")
    protocol: Optional[Protocol] = Field(None, description="Protocol (ICMP, TCP, UDP)")
    dst_port: Optional[int] = Field(None, ge=1, le=65535, description="Destination port (TCP/UDP)")
    src_port: Optional[int] = Field(None, ge=1, le=65535, description="Source port (TCP/UDP)")

    class Config:
        json_schema_extra = {
            "example": {
                "snapshot": "my-snapshot",
                "network": "default",
                "src_node": "router1",
                "dst_ip": "10.0.0.1",
                "protocol": "ICMP"
            }
        }


# --- User Story 2: Bulk Reachability Testing ---

class BulkReachabilityRequest(BaseModel):
    """Request model for bulk reachability testing from all nodes."""

    snapshot: str = Field(..., min_length=1, description="Snapshot name")
    network: str = Field(default="default", description="Network name")
    dst_ip: str = Field(..., description="Destination IP address")
    protocol: Optional[Protocol] = Field(None, description="Protocol (ICMP, TCP, UDP)")
    dst_port: Optional[int] = Field(None, ge=1, le=65535, description="Destination port (TCP/UDP)")
    max_parallel: int = Field(default=10, ge=1, le=50, description="Maximum parallel queries")

    class Config:
        json_schema_extra = {
            "example": {
                "snapshot": "my-snapshot",
                "dst_ip": "8.8.8.8",
                "protocol": "ICMP",
                "max_parallel": 10
            }
        }


class NodeReachabilityResult(BaseModel):
    """Result of reachability test for a single node."""

    node: str = Field(..., description="Node hostname")
    status: ReachabilityStatus = Field(..., description="Reachability status")
    disposition: Optional[str] = Field(None, description="Batfish disposition")
    failure_reason: Optional[str] = Field(None, description="Failure reason if unreachable")
    blocking_acl: Optional[str] = Field(None, description="ACL blocking traffic")
    flow_trace: Optional[FlowTrace] = Field(None, description="Detailed flow trace")


class BulkReachabilityResult(BaseModel):
    """Result of bulk reachability test from all nodes."""

    query_id: str = Field(..., description="Query ID")
    executed_at: datetime = Field(default_factory=datetime.utcnow, description="Execution timestamp")
    dst_ip: str = Field(..., description="Destination IP")
    protocol: Optional[str] = Field(None, description="Protocol used")
    total_nodes: int = Field(..., ge=0, description="Total nodes tested")
    reachable_count: int = Field(..., ge=0, description="Reachable nodes count")
    unreachable_count: int = Field(..., ge=0, description="Unreachable nodes count")
    error_count: int = Field(..., ge=0, description="Error nodes count")
    execution_time_ms: int = Field(..., ge=0, description="Execution time in ms")
    results: List[NodeReachabilityResult] = Field(default_factory=list, description="Per-node results")


# --- User Story 3: ACL Unreachable Rule Detection ---

class ACLUnreachableRuleRequest(BaseModel):
    """Request model for detecting unreachable ACL rules."""

    snapshot: str = Field(..., min_length=1, description="Snapshot name")
    network: str = Field(default="default", description="Network name")
    filter_pattern: str = Field(default="/.*/", description="Filter name pattern (regex)")
    nodes: Optional[List[str]] = Field(None, description="Target nodes (all if not specified)")

    class Config:
        json_schema_extra = {
            "example": {
                "snapshot": "my-snapshot",
                "filter_pattern": "/.*/",
                "nodes": None
            }
        }


class ShadowedRule(BaseModel):
    """Information about a shadowed (unreachable) ACL rule."""

    node: str = Field(..., description="Node hostname")
    filter_name: str = Field(..., description="ACL/filter name")
    line_index: int = Field(..., ge=0, description="Shadowed rule line number")
    line_content: str = Field(..., description="Shadowed rule content")
    blocking_line_index: int = Field(..., ge=0, description="Blocking rule line number")
    blocking_line_content: str = Field(..., description="Blocking rule content")
    different_action: bool = Field(default=False, description="Actions differ (permit vs deny)")


class ACLUnreachableRuleResult(BaseModel):
    """Result of ACL unreachable rule detection."""

    query_id: str = Field(..., description="Query ID")
    executed_at: datetime = Field(default_factory=datetime.utcnow, description="Execution timestamp")
    total_rules_analyzed: int = Field(..., ge=0, description="Total rules analyzed")
    unreachable_count: int = Field(..., ge=0, description="Unreachable rules count")
    execution_time_ms: int = Field(..., ge=0, description="Execution time in ms")
    shadowed_rules: List[ShadowedRule] = Field(default_factory=list, description="Shadowed rules")


# --- User Story 4: Failure Simulation ---

class FailureSimulationRequest(BaseModel):
    """Request model for failure simulation."""

    snapshot: str = Field(..., min_length=1, description="Snapshot name")
    network: str = Field(default="default", description="Network name")
    failed_nodes: Optional[List[str]] = Field(None, description="Nodes to simulate failure")
    failed_interfaces: Optional[List[str]] = Field(
        None,
        description="Interfaces to simulate failure (format: node[interface])"
    )
    src_node: str = Field(..., min_length=1, description="Source node")
    dst_ip: str = Field(..., description="Destination IP")
    protocol: Optional[Protocol] = Field(None, description="Protocol")

    class Config:
        json_schema_extra = {
            "example": {
                "snapshot": "my-snapshot",
                "failed_nodes": ["router2"],
                "src_node": "router1",
                "dst_ip": "10.0.0.100"
            }
        }


class FailureSimulationResult(BaseModel):
    """Result of failure simulation."""

    query_id: str = Field(..., description="Query ID")
    executed_at: datetime = Field(default_factory=datetime.utcnow, description="Execution timestamp")
    failed_components: List[str] = Field(default_factory=list, description="Components disabled")
    original_path_exists: bool = Field(..., description="Path existed before failure")
    alternate_path_exists: bool = Field(..., description="Alternate path exists")
    is_spof: bool = Field(..., description="Is Single Point of Failure")
    execution_time_ms: int = Field(..., ge=0, description="Execution time in ms")
    original_trace: Optional[FlowTrace] = Field(None, description="Original path trace")
    alternate_trace: Optional[FlowTrace] = Field(None, description="Alternate path trace")


# --- User Story 5: ACL Diff ---

class ACLDiffRequest(BaseModel):
    """Request model for ACL behavior diff between snapshots."""

    snapshot_before: str = Field(..., min_length=1, description="Before snapshot name")
    snapshot_after: str = Field(..., min_length=1, description="After snapshot name")
    network: str = Field(default="default", description="Network name")
    filter_pattern: Optional[str] = Field(None, description="Filter name pattern")

    class Config:
        json_schema_extra = {
            "example": {
                "snapshot_before": "snapshot-v1",
                "snapshot_after": "snapshot-v2"
            }
        }


class ACLBehaviorChange(BaseModel):
    """Details of ACL behavior change between snapshots."""

    traffic_pattern: str = Field(..., description="Traffic pattern description")
    action_before: ACLAction = Field(..., description="Action before change")
    action_after: ACLAction = Field(..., description="Action after change")
    filter_name: str = Field(..., description="Related filter name")
    line_before: Optional[str] = Field(None, description="Matching rule before")
    line_after: Optional[str] = Field(None, description="Matching rule after")


class ACLDiffResult(BaseModel):
    """Result of ACL diff between snapshots."""

    query_id: str = Field(..., description="Query ID")
    executed_at: datetime = Field(default_factory=datetime.utcnow, description="Execution timestamp")
    snapshot_before: str = Field(..., description="Before snapshot")
    snapshot_after: str = Field(..., description="After snapshot")
    total_changes: int = Field(..., ge=0, description="Total changes detected")
    permit_to_deny: int = Field(..., ge=0, description="Permit to deny changes")
    deny_to_permit: int = Field(..., ge=0, description="Deny to permit changes")
    execution_time_ms: int = Field(..., ge=0, description="Execution time in ms")
    changes: List[ACLBehaviorChange] = Field(default_factory=list, description="Change details")


# --- User Story 6: Config Validation ---

class ConfigValidationRequest(BaseModel):
    """Request model for configuration validation."""

    snapshot: str = Field(..., min_length=1, description="Snapshot name")
    network: str = Field(default="default", description="Network name")
    validation_types: Optional[List[IssueCategory]] = Field(
        None,
        description="Validation types (PARSE, UNDEFINED_REF, UNUSED, LOGIC)"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "snapshot": "my-snapshot",
                "validation_types": ["PARSE", "UNDEFINED_REF", "UNUSED"]
            }
        }


class ConfigIssue(BaseModel):
    """A single configuration issue."""

    severity: IssueSeverity = Field(..., description="Issue severity")
    category: IssueCategory = Field(..., description="Issue category")
    node: str = Field(..., description="Node hostname")
    filename: Optional[str] = Field(None, description="Configuration filename")
    line_number: Optional[int] = Field(None, ge=1, description="Line number")
    message: str = Field(..., description="Issue description")
    suggestion: Optional[str] = Field(None, description="Suggested fix")


class ConfigValidationResult(BaseModel):
    """Result of configuration validation."""

    query_id: str = Field(..., description="Query ID")
    executed_at: datetime = Field(default_factory=datetime.utcnow, description="Execution timestamp")
    total_issues: int = Field(..., ge=0, description="Total issues found")
    error_count: int = Field(..., ge=0, description="Error count")
    warning_count: int = Field(..., ge=0, description="Warning count")
    info_count: int = Field(..., ge=0, description="Info count")
    execution_time_ms: int = Field(..., ge=0, description="Execution time in ms")
    issues: List[ConfigIssue] = Field(default_factory=list, description="Issue details")
