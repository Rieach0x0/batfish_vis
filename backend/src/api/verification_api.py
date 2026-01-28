"""
Verification API endpoints.

Provides REST API endpoints for network configuration verification
including reachability, ACL, and routing queries.
"""

import logging
import re
from typing import List, Optional
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, validator

from ..models.verification import (
    VerificationResult,
    ProtocolReachabilityRequest,
    BulkReachabilityRequest,
    BulkReachabilityResult,
    ACLUnreachableRuleRequest,
    ACLUnreachableRuleResult,
    FailureSimulationRequest,
    FailureSimulationResult,
    ACLDiffRequest,
    ACLDiffResult,
    ConfigValidationRequest,
    ConfigValidationResult,
    Protocol,
)
from ..services.batfish_service import BatfishService
from ..services.verification_service import VerificationService
from ..exceptions import BatfishException
from ..config import settings


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/verification", tags=["verification"])

# Initialize services
bf_service = BatfishService(host=settings.batfish_host, port=settings.batfish_port)
verification_service = VerificationService(bf_service.session)


# Request models

class ReachabilityRequest(BaseModel):
    """Request model for reachability verification."""

    snapshot: str = Field(..., min_length=1, description="Snapshot name")
    network: str = Field(default="default", description="Network name")
    src_ip: Optional[str] = Field(None, description="Source IP address (optional, uses all IPs from source node if not provided)")
    dst_ip: str = Field(..., description="Destination IP address")
    src_node: Optional[str] = Field(None, description="Optional source node hostname")

    @validator('src_ip', 'dst_ip')
    def validate_ip_address(cls, v):
        """Validate IP address format."""
        # Skip validation if src_ip is None
        if v is None:
            return v

        ip_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
        if not re.match(ip_pattern, v):
            raise ValueError(f"Invalid IP address format: {v}")

        # Validate octets are 0-255
        octets = v.split('.')
        for octet in octets:
            if not 0 <= int(octet) <= 255:
                raise ValueError(f"Invalid IP address: {v}")

        return v


class ACLRequest(BaseModel):
    """Request model for ACL verification."""

    snapshot: str = Field(..., min_length=1, description="Snapshot name")
    network: str = Field(default="default", description="Network name")
    filter_name: str = Field(..., min_length=1, description="ACL/filter name or pattern")
    src_ip: str = Field(..., description="Source IP address")
    dst_ip: str = Field(..., description="Destination IP address")
    protocol: Optional[str] = Field(None, description="Protocol (TCP, UDP, ICMP)")

    @validator('src_ip', 'dst_ip')
    def validate_ip_address(cls, v):
        """Validate IP address format."""
        ip_pattern = r'^(\d{1,3}\.){3}\d{1,3}$'
        if not re.match(ip_pattern, v):
            raise ValueError(f"Invalid IP address format: {v}")

        octets = v.split('.')
        for octet in octets:
            if not 0 <= int(octet) <= 255:
                raise ValueError(f"Invalid IP address: {v}")

        return v

    @validator('protocol')
    def validate_protocol(cls, v):
        """Validate protocol value."""
        if v is not None:
            valid_protocols = ['TCP', 'UDP', 'ICMP', 'tcp', 'udp', 'icmp']
            if v not in valid_protocols:
                raise ValueError(f"Invalid protocol: {v}. Must be TCP, UDP, or ICMP")
            return v.upper()
        return v


class RoutingRequest(BaseModel):
    """Request model for routing verification."""

    snapshot: str = Field(..., min_length=1, description="Snapshot name")
    network: str = Field(default="default", description="Network name")
    nodes: Optional[List[str]] = Field(None, description="Optional list of node hostnames")
    network_filter: Optional[str] = Field(None, description="Optional network prefix (e.g., 10.0.0.0/8)")

    @validator('network_filter')
    def validate_network_prefix(cls, v):
        """Validate network prefix format."""
        if v is not None:
            # Simple CIDR validation
            cidr_pattern = r'^(\d{1,3}\.){3}\d{1,3}/\d{1,2}$'
            if not re.match(cidr_pattern, v):
                raise ValueError(f"Invalid network prefix format: {v}. Expected CIDR notation (e.g., 10.0.0.0/8)")
        return v


# Endpoints

@router.post("/reachability", response_model=VerificationResult)
async def verify_reachability(request: ReachabilityRequest):
    """
    Verify network reachability between source and destination IPs.

    Executes Batfish reachability analysis to determine if traffic from
    source IP can reach destination IP, and provides flow traces showing
    the packet path through the network.

    Args:
        request: Reachability verification request

    Returns:
        VerificationResult with flow traces

    Raises:
        HTTPException: If validation fails or query encounters an error
    """
    try:
        logger.info(
            f"Reachability verification request",
            extra={
                "snapshot": request.snapshot,
                "src_ip": request.src_ip,
                "dst_ip": request.dst_ip,
                "src_node": request.src_node
            }
        )

        result = verification_service.verify_reachability(
            snapshot_name=request.snapshot,
            src_ip=request.src_ip,
            dst_ip=request.dst_ip,
            network_name=request.network,
            src_node=request.src_node
        )

        return result

    except BatfishException as e:
        logger.error(f"Batfish error in reachability verification: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batfish verification failed: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Unexpected error in reachability verification: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/acl", response_model=VerificationResult)
async def verify_acl(request: ACLRequest):
    """
    Verify ACL/filter behavior for specified traffic.

    Executes Batfish searchFilters query to determine which ACL lines
    match the specified traffic and what action is taken.

    Args:
        request: ACL verification request

    Returns:
        VerificationResult with ACL match results

    Raises:
        HTTPException: If validation fails or query encounters an error
    """
    try:
        logger.info(
            f"ACL verification request",
            extra={
                "snapshot": request.snapshot,
                "filter_name": request.filter_name,
                "src_ip": request.src_ip,
                "dst_ip": request.dst_ip,
                "protocol": request.protocol
            }
        )

        result = verification_service.verify_acl(
            snapshot_name=request.snapshot,
            filter_name=request.filter_name,
            src_ip=request.src_ip,
            dst_ip=request.dst_ip,
            network_name=request.network,
            protocol=request.protocol
        )

        return result

    except BatfishException as e:
        logger.error(f"Batfish error in ACL verification: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batfish verification failed: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Unexpected error in ACL verification: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/routing", response_model=VerificationResult)
async def verify_routing(request: RoutingRequest):
    """
    Verify routing table entries.

    Executes Batfish routes query to retrieve routing table information
    for specified nodes and/or networks.

    Args:
        request: Routing verification request

    Returns:
        VerificationResult with route entries

    Raises:
        HTTPException: If validation fails or query encounters an error
    """
    try:
        logger.info(
            f"Routing verification request",
            extra={
                "snapshot": request.snapshot,
                "nodes": request.nodes,
                "network_filter": request.network_filter
            }
        )

        result = verification_service.verify_routing(
            snapshot_name=request.snapshot,
            network_name=request.network,
            nodes=request.nodes,
            network_filter=request.network_filter
        )

        return result

    except BatfishException as e:
        logger.error(f"Batfish error in routing verification: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batfish verification failed: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Unexpected error in routing verification: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


# ============================================================================
# Advanced Verification Endpoints (Feature 004)
# ============================================================================

@router.post("/reachability/protocol", response_model=VerificationResult)
async def verify_protocol_reachability(request: ProtocolReachabilityRequest):
    """
    Verify protocol-specific reachability.

    Executes Batfish reachability analysis with protocol (ICMP/TCP/UDP)
    and optional port specification.

    Args:
        request: Protocol reachability request

    Returns:
        VerificationResult with flow traces
    """
    try:
        logger.info(
            f"Protocol reachability request",
            extra={
                "snapshot": request.snapshot,
                "src_node": request.src_node,
                "dst_ip": request.dst_ip,
                "protocol": request.protocol.value if request.protocol else None,
                "dst_port": request.dst_port
            }
        )

        result = verification_service.verify_reachability_with_protocol(
            snapshot_name=request.snapshot,
            src_node=request.src_node,
            dst_ip=request.dst_ip,
            network_name=request.network,
            protocol=request.protocol,
            dst_port=request.dst_port,
            src_port=request.src_port
        )

        return result

    except BatfishException as e:
        logger.error(f"Batfish error in protocol reachability: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batfish verification failed: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Unexpected error in protocol reachability: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/bulk-reachability", response_model=BulkReachabilityResult)
async def verify_bulk_reachability(request: BulkReachabilityRequest):
    """
    Execute bulk reachability test from all nodes.

    Tests reachability from every node in the network to the specified
    destination IP address, running queries in parallel.

    Args:
        request: Bulk reachability request

    Returns:
        BulkReachabilityResult with per-node results
    """
    try:
        logger.info(
            f"Bulk reachability request",
            extra={
                "snapshot": request.snapshot,
                "dst_ip": request.dst_ip,
                "protocol": request.protocol.value if request.protocol else None,
                "max_parallel": request.max_parallel
            }
        )

        result = verification_service.verify_bulk_reachability(
            snapshot_name=request.snapshot,
            dst_ip=request.dst_ip,
            network_name=request.network,
            protocol=request.protocol,
            dst_port=request.dst_port,
            max_parallel=request.max_parallel
        )

        return result

    except BatfishException as e:
        logger.error(f"Batfish error in bulk reachability: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batfish verification failed: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Unexpected error in bulk reachability: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/acl-unreachable", response_model=ACLUnreachableRuleResult)
async def detect_acl_unreachable_rules(request: ACLUnreachableRuleRequest):
    """
    Detect unreachable (shadowed) ACL rules.

    Analyzes ACL configurations to find rules that can never match
    any traffic because they are shadowed by earlier rules.

    Args:
        request: ACL unreachable rule detection request

    Returns:
        ACLUnreachableRuleResult with shadowed rules
    """
    try:
        logger.info(
            f"ACL unreachable rule detection request",
            extra={
                "snapshot": request.snapshot,
                "filter_pattern": request.filter_pattern,
                "nodes": request.nodes
            }
        )

        result = verification_service.detect_acl_unreachable_rules(
            snapshot_name=request.snapshot,
            network_name=request.network,
            filter_pattern=request.filter_pattern,
            nodes=request.nodes
        )

        return result

    except BatfishException as e:
        logger.error(f"Batfish error in ACL unreachable detection: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batfish verification failed: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Unexpected error in ACL unreachable detection: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/failure-simulation", response_model=FailureSimulationResult)
async def simulate_failure(request: FailureSimulationRequest):
    """
    Simulate node/interface failure.

    Tests what happens to network connectivity when specified nodes
    or interfaces fail. Detects single points of failure (SPOF).

    Args:
        request: Failure simulation request

    Returns:
        FailureSimulationResult with alternate path analysis
    """
    try:
        logger.info(
            f"Failure simulation request",
            extra={
                "snapshot": request.snapshot,
                "failed_nodes": request.failed_nodes,
                "failed_interfaces": request.failed_interfaces,
                "src_node": request.src_node,
                "dst_ip": request.dst_ip
            }
        )

        if not request.failed_nodes and not request.failed_interfaces:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one failed_nodes or failed_interfaces is required"
            )

        result = verification_service.simulate_failure(
            snapshot_name=request.snapshot,
            src_node=request.src_node,
            dst_ip=request.dst_ip,
            network_name=request.network,
            failed_nodes=request.failed_nodes,
            failed_interfaces=request.failed_interfaces,
            protocol=request.protocol
        )

        return result

    except BatfishException as e:
        logger.error(f"Batfish error in failure simulation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batfish verification failed: {str(e)}"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in failure simulation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/acl-diff", response_model=ACLDiffResult)
async def compare_acl_behavior(request: ACLDiffRequest):
    """
    Compare ACL behavior between two snapshots.

    Analyzes how ACL behavior changes between the before and after
    snapshots, identifying permit-to-deny and deny-to-permit changes.

    Args:
        request: ACL diff request

    Returns:
        ACLDiffResult with behavior changes
    """
    try:
        logger.info(
            f"ACL diff request",
            extra={
                "snapshot_before": request.snapshot_before,
                "snapshot_after": request.snapshot_after,
                "filter_pattern": request.filter_pattern
            }
        )

        result = verification_service.compare_acl_behavior(
            snapshot_before=request.snapshot_before,
            snapshot_after=request.snapshot_after,
            network_name=request.network,
            filter_pattern=request.filter_pattern
        )

        return result

    except BatfishException as e:
        logger.error(f"Batfish error in ACL diff: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batfish verification failed: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Unexpected error in ACL diff: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.post("/config-validation", response_model=ConfigValidationResult)
async def validate_config(request: ConfigValidationRequest):
    """
    Validate configuration files.

    Checks configuration for syntax errors, undefined references,
    unused structures, and logical issues.

    Args:
        request: Config validation request

    Returns:
        ConfigValidationResult with issues found
    """
    try:
        logger.info(
            f"Config validation request",
            extra={
                "snapshot": request.snapshot,
                "validation_types": [v.value for v in request.validation_types] if request.validation_types else None
            }
        )

        result = verification_service.validate_config(
            snapshot_name=request.snapshot,
            network_name=request.network,
            validation_types=request.validation_types
        )

        return result

    except BatfishException as e:
        logger.error(f"Batfish error in config validation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batfish verification failed: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Unexpected error in config validation: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )


@router.get("/export")
async def export_result(result_id: str, format: str = "json"):
    """
    Export verification result as CSV or JSON.

    Args:
        result_id: Query result ID
        format: Export format (csv or json)

    Returns:
        Exported file content
    """
    from fastapi.responses import Response

    try:
        logger.info(f"Export request for result_id={result_id}, format={format}")

        result = verification_service.get_cached_result(result_id)
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Result not found: {result_id}"
            )

        if format.lower() == "csv":
            content = verification_service.export_result_csv(result)
            return Response(
                content=content,
                media_type="text/csv",
                headers={
                    "Content-Disposition": f"attachment; filename=result_{result_id}.csv"
                }
            )
        else:
            content = verification_service.export_result_json(result)
            return Response(
                content=content,
                media_type="application/json",
                headers={
                    "Content-Disposition": f"attachment; filename=result_{result_id}.json"
                }
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in export: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected error: {str(e)}"
        )
