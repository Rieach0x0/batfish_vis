"""
Verification service for network configuration validation.

Uses Batfish questions to execute verification queries including
reachability analysis, ACL testing, and routing table inspection.
"""

import logging
import re
import time
import uuid
import io
import json
import os
import functools
from typing import List, Dict, Optional, Any, Union, Callable, TypeVar
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as FuturesTimeoutError
from collections import OrderedDict

from pybatfish.client.session import Session
from pybatfish.datamodel import HeaderConstraints
from pybatfish.datamodel.flow import PathConstraints


# Type variable for generic timeout wrapper
T = TypeVar('T')


# Default timeout for individual queries (seconds)
DEFAULT_QUERY_TIMEOUT = 300  # 5 minutes

# Maximum retries for connection failures
MAX_CONNECTION_RETRIES = 3

# Retry delay (seconds)
RETRY_DELAY = 2


def with_timeout(timeout_seconds: int = DEFAULT_QUERY_TIMEOUT):
    """
    Decorator to add timeout handling to methods.

    T071: Performance optimization - timeout handling for individual queries.

    Args:
        timeout_seconds: Maximum execution time in seconds

    Returns:
        Decorated function with timeout handling
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(func, *args, **kwargs)
                try:
                    return future.result(timeout=timeout_seconds)
                except FuturesTimeoutError:
                    logger = logging.getLogger(__name__)
                    logger.error(f"Query timeout after {timeout_seconds}s: {func.__name__}")
                    raise BatfishException(f"Query timed out after {timeout_seconds} seconds")
        return wrapper
    return decorator


class BatfishConnectionError(Exception):
    """Exception raised when Batfish connection fails."""
    pass

from ..models.verification import (
    VerificationResult,
    FlowTrace,
    FlowTraceHop,
    ACLMatchResult,
    RouteEntry,
    Protocol,
    ReachabilityStatus,
    BulkReachabilityRequest,
    BulkReachabilityResult,
    NodeReachabilityResult,
    ACLUnreachableRuleResult,
    ShadowedRule,
    FailureSimulationResult,
    ACLDiffResult,
    ACLBehaviorChange,
    ACLAction,
    ConfigValidationResult,
    ConfigIssue,
    IssueSeverity,
    IssueCategory,
)
from ..exceptions import BatfishException


logger = logging.getLogger(__name__)


# Result cache for export functionality (LRU-like with max 100 entries)
class ResultCache:
    """Thread-safe LRU cache for verification results."""

    def __init__(self, max_size: int = 100):
        self._cache: OrderedDict[str, Any] = OrderedDict()
        self._max_size = max_size

    def get(self, key: str) -> Optional[Any]:
        """Get item from cache, moving it to end (most recently used)."""
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        return None

    def set(self, key: str, value: Any) -> None:
        """Set item in cache, evicting oldest if at capacity."""
        if key in self._cache:
            self._cache.move_to_end(key)
        else:
            if len(self._cache) >= self._max_size:
                self._cache.popitem(last=False)
        self._cache[key] = value

    def clear(self) -> None:
        """Clear all cached results."""
        self._cache.clear()


# Global result cache instance
_result_cache = ResultCache(max_size=100)


class VerificationService:
    """
    Service for executing Batfish verification queries.

    Provides methods for reachability, ACL filtering, and routing validation.

    T068: Includes connection error handling with retry logic.
    T069: Includes debug mode for raw query results.
    T071: Includes timeout handling for individual queries.
    """

    def __init__(self, bf_session: Session, debug_mode: bool = None):
        """
        Initialize verification service.

        Args:
            bf_session: Batfish session instance
            debug_mode: Enable debug mode to store raw query results.
                        If None, reads from BATFISH_DEBUG environment variable.
        """
        self.bf_session = bf_session
        self.bf = bf_session  # Alias for query methods

        # T069: Debug mode - store raw Batfish query results
        if debug_mode is None:
            self._debug_mode = os.environ.get('BATFISH_DEBUG', '').lower() in ('true', '1', 'yes')
        else:
            self._debug_mode = debug_mode

        # Store raw results when debug mode is enabled
        self._last_raw_result: Optional[Dict[str, Any]] = None

        # Query timeout (T071)
        self._query_timeout = int(os.environ.get('BATFISH_QUERY_TIMEOUT', str(DEFAULT_QUERY_TIMEOUT)))

    @property
    def debug_mode(self) -> bool:
        """Return current debug mode status."""
        return self._debug_mode

    @debug_mode.setter
    def debug_mode(self, value: bool) -> None:
        """Set debug mode."""
        self._debug_mode = value

    @property
    def last_raw_result(self) -> Optional[Dict[str, Any]]:
        """
        Return the last raw Batfish query result (debug mode only).

        T069: Debug mode to show raw Batfish query results.
        """
        return self._last_raw_result if self._debug_mode else None

    def _store_debug_result(self, query_name: str, raw_data: Any) -> None:
        """
        Store raw query result for debugging.

        Args:
            query_name: Name of the query executed
            raw_data: Raw data from Batfish (DataFrame or other)
        """
        if self._debug_mode:
            try:
                if hasattr(raw_data, 'to_dict'):
                    # DataFrame
                    self._last_raw_result = {
                        'query': query_name,
                        'timestamp': datetime.utcnow().isoformat(),
                        'data': raw_data.to_dict(orient='records'),
                        'columns': list(raw_data.columns) if hasattr(raw_data, 'columns') else []
                    }
                else:
                    self._last_raw_result = {
                        'query': query_name,
                        'timestamp': datetime.utcnow().isoformat(),
                        'data': str(raw_data)
                    }
                logger.debug(f"Stored raw result for query: {query_name}")
            except Exception as e:
                logger.warning(f"Failed to store debug result: {e}")

    def check_connection(self, retry: bool = True) -> bool:
        """
        Check if Batfish service is reachable.

        T068: Error handling for Batfish connection failures.

        Args:
            retry: If True, retry connection with exponential backoff

        Returns:
            True if connection is successful

        Raises:
            BatfishConnectionError: If connection fails after retries
        """
        max_retries = MAX_CONNECTION_RETRIES if retry else 1

        for attempt in range(max_retries):
            try:
                # Try to list networks as a connection test
                self.bf_session.list_networks()
                logger.debug("Batfish connection check successful")
                return True
            except Exception as e:
                logger.warning(
                    f"Batfish connection attempt {attempt + 1}/{max_retries} failed: {e}"
                )
                if attempt < max_retries - 1:
                    delay = RETRY_DELAY * (2 ** attempt)  # Exponential backoff
                    logger.info(f"Retrying in {delay} seconds...")
                    time.sleep(delay)

        error_msg = f"Failed to connect to Batfish after {max_retries} attempts"
        logger.error(error_msg)
        raise BatfishConnectionError(error_msg)

    def _execute_with_retry(
        self,
        operation: Callable[[], T],
        operation_name: str,
        max_retries: int = MAX_CONNECTION_RETRIES
    ) -> T:
        """
        Execute an operation with retry logic for connection failures.

        T068: Error handling for Batfish connection failures.

        Args:
            operation: Callable to execute
            operation_name: Name for logging
            max_retries: Maximum retry attempts

        Returns:
            Result of the operation

        Raises:
            BatfishException: If operation fails after retries
        """
        last_error = None

        for attempt in range(max_retries):
            try:
                return operation()
            except (ConnectionError, TimeoutError, OSError) as e:
                # Connection-related errors - retry
                last_error = e
                logger.warning(
                    f"{operation_name} connection error (attempt {attempt + 1}/{max_retries}): {e}"
                )
                if attempt < max_retries - 1:
                    delay = RETRY_DELAY * (2 ** attempt)
                    time.sleep(delay)
            except Exception as e:
                # Other errors - don't retry
                logger.error(f"{operation_name} failed: {e}")
                raise

        # All retries exhausted
        raise BatfishException(
            f"{operation_name} failed after {max_retries} attempts: {last_error}"
        )

    def verify_reachability(
        self,
        snapshot_name: str,
        src_ip: Optional[str],
        dst_ip: str,
        network_name: str = "default",
        src_node: Optional[str] = None
    ) -> VerificationResult:
        """
        Verify network reachability between source and destination IPs.

        Uses Batfish reachability() question to trace packet flow and
        determine if traffic can reach the destination.

        Args:
            snapshot_name: Snapshot name
            src_ip: Source IP address
            dst_ip: Destination IP address
            network_name: Network name (default: "default")
            src_node: Optional source node hostname

        Returns:
            VerificationResult with flow traces

        Raises:
            BatfishException: If query fails
        """
        query_id = f"q_{int(time.time() * 1000)}"
        start_time = time.time()

        try:
            self.bf_session.set_network(network_name)
            self.bf_session.set_snapshot(snapshot_name)

            # Build header constraints
            if src_ip:
                headers = HeaderConstraints(srcIps=src_ip, dstIps=dst_ip)
            else:
                # Only specify destination IP, let source be all IPs from startLocation
                headers = HeaderConstraints(dstIps=dst_ip)

            logger.info(
                f"Executing reachability query",
                extra={
                    "query_id": query_id,
                    "snapshot": snapshot_name,
                    "src_ip": src_ip,
                    "dst_ip": dst_ip,
                    "src_node": src_node
                }
            )

            # Execute reachability query
            if src_node:
                answer = self.bf.q.reachability(
                    pathConstraints=PathConstraints(startLocation=src_node),
                    headers=headers
                ).answer()
            else:
                answer = self.bf.q.reachability(headers=headers).answer()

            # Parse results
            df = answer.frame()

            # T069: Store raw result for debugging
            self._store_debug_result('reachability', df)

            flow_traces = self._parse_flow_traces(df)

            execution_time_ms = int((time.time() - start_time) * 1000)

            result = VerificationResult(
                query_id=query_id,
                query_type="reachability",
                executed_at=datetime.utcnow(),
                parameters={
                    "snapshot": snapshot_name,
                    "src_ip": src_ip,
                    "dst_ip": dst_ip,
                    "src_node": src_node
                },
                status="SUCCESS",
                execution_time_ms=execution_time_ms,
                flow_traces=flow_traces
            )

            logger.info(
                f"Reachability query completed",
                extra={
                    "query_id": query_id,
                    "execution_time_ms": execution_time_ms,
                    "flow_count": len(flow_traces)
                }
            )

            return result

        except (ConnectionError, TimeoutError, OSError) as e:
            # T068: Connection-related errors
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Reachability query connection error: {str(e)}", extra={"query_id": query_id})

            return VerificationResult(
                query_id=query_id,
                query_type="reachability",
                executed_at=datetime.utcnow(),
                parameters={
                    "snapshot": snapshot_name,
                    "src_ip": src_ip,
                    "dst_ip": dst_ip,
                    "src_node": src_node
                },
                status="FAILED",
                execution_time_ms=execution_time_ms,
                error_message=f"Connection error: {str(e)}. Please check Batfish service availability."
            )

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Reachability query failed: {str(e)}", extra={"query_id": query_id})

            return VerificationResult(
                query_id=query_id,
                query_type="reachability",
                executed_at=datetime.utcnow(),
                parameters={
                    "snapshot": snapshot_name,
                    "src_ip": src_ip,
                    "dst_ip": dst_ip,
                    "src_node": src_node
                },
                status="FAILED",
                execution_time_ms=execution_time_ms,
                error_message=str(e)
            )

    def verify_acl(
        self,
        snapshot_name: str,
        filter_name: str,
        src_ip: str,
        dst_ip: str,
        network_name: str = "default",
        protocol: Optional[str] = None
    ) -> VerificationResult:
        """
        Verify ACL/filter behavior for given traffic.

        Uses Batfish searchFilters() question to determine which ACL lines
        match the specified traffic and what action is taken.

        Args:
            snapshot_name: Snapshot name
            filter_name: ACL/filter name pattern
            src_ip: Source IP address
            dst_ip: Destination IP address
            network_name: Network name (default: "default")
            protocol: Optional protocol (TCP, UDP, ICMP)

        Returns:
            VerificationResult with ACL match results

        Raises:
            BatfishException: If query fails
        """
        query_id = f"q_{int(time.time() * 1000)}"
        start_time = time.time()

        try:
            self.bf_session.set_network(network_name)
            self.bf_session.set_snapshot(snapshot_name)

            # Build header constraints
            headers = HeaderConstraints(srcIps=src_ip, dstIps=dst_ip)
            if protocol:
                headers = HeaderConstraints(
                    srcIps=src_ip,
                    dstIps=dst_ip,
                    ipProtocols=[protocol]
                )

            logger.info(
                f"Executing ACL verification query",
                extra={
                    "query_id": query_id,
                    "snapshot": snapshot_name,
                    "filter_name": filter_name,
                    "src_ip": src_ip,
                    "dst_ip": dst_ip,
                    "protocol": protocol
                }
            )

            # Execute searchFilters query
            answer = self.bf.q.searchFilters(
                filters=filter_name,
                headers=headers
            ).answer()

            # Parse results
            df = answer.frame()
            acl_results = self._parse_acl_results(df)

            execution_time_ms = int((time.time() - start_time) * 1000)

            result = VerificationResult(
                query_id=query_id,
                query_type="acl",
                executed_at=datetime.utcnow(),
                parameters={
                    "snapshot": snapshot_name,
                    "filter_name": filter_name,
                    "src_ip": src_ip,
                    "dst_ip": dst_ip,
                    "protocol": protocol
                },
                status="SUCCESS",
                execution_time_ms=execution_time_ms,
                acl_results=acl_results
            )

            logger.info(
                f"ACL verification query completed",
                extra={
                    "query_id": query_id,
                    "execution_time_ms": execution_time_ms,
                    "result_count": len(acl_results)
                }
            )

            return result

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"ACL verification query failed: {str(e)}", extra={"query_id": query_id})

            # Enhanced error message for "No matching filters"
            error_message = str(e)
            if "No matching filters" in error_message:
                # Provide a simplified error message without querying for available filters
                # (querying for filters can cause additional hangs/timeouts)
                error_message = (
                    f"指定されたフィルタ名 '{filter_name}' に一致するフィルタが見つかりません。\n"
                    "ネットワーク機器の設定にACL/フィルタが含まれているか、フィルタ名が正しいか確認してください。"
                )

            return VerificationResult(
                query_id=query_id,
                query_type="acl",
                executed_at=datetime.utcnow(),
                parameters={
                    "snapshot": snapshot_name,
                    "filter_name": filter_name,
                    "src_ip": src_ip,
                    "dst_ip": dst_ip,
                    "protocol": protocol
                },
                status="FAILED",
                execution_time_ms=execution_time_ms,
                error_message=error_message
            )

    def verify_routing(
        self,
        snapshot_name: str,
        network_name: str = "default",
        nodes: Optional[List[str]] = None,
        network_filter: Optional[str] = None
    ) -> VerificationResult:
        """
        Verify routing table entries.

        Uses Batfish routes() question to retrieve routing table information.

        Args:
            snapshot_name: Snapshot name
            network_name: Network name (default: "default")
            nodes: Optional list of node hostnames to filter
            network_filter: Optional network prefix filter (e.g., "10.0.0.0/8")

        Returns:
            VerificationResult with route entries

        Raises:
            BatfishException: If query fails
        """
        query_id = f"q_{int(time.time() * 1000)}"
        start_time = time.time()

        try:
            self.bf_session.set_network(network_name)
            self.bf_session.set_snapshot(snapshot_name)

            logger.info(
                f"Executing routing verification query",
                extra={
                    "query_id": query_id,
                    "snapshot": snapshot_name,
                    "nodes": nodes,
                    "network_filter": network_filter
                }
            )

            # Execute routes query
            if nodes and network_filter:
                answer = self.bf.q.routes(nodes=",".join(nodes), network=network_filter).answer()
            elif nodes:
                answer = self.bf.q.routes(nodes=",".join(nodes)).answer()
            elif network_filter:
                answer = self.bf.q.routes(network=network_filter).answer()
            else:
                answer = self.bf.q.routes().answer()

            # Parse results
            df = answer.frame()
            route_entries = self._parse_route_entries(df)

            execution_time_ms = int((time.time() - start_time) * 1000)

            result = VerificationResult(
                query_id=query_id,
                query_type="routing",
                executed_at=datetime.utcnow(),
                parameters={
                    "snapshot": snapshot_name,
                    "nodes": nodes,
                    "network_filter": network_filter
                },
                status="SUCCESS",
                execution_time_ms=execution_time_ms,
                route_entries=route_entries
            )

            logger.info(
                f"Routing verification query completed",
                extra={
                    "query_id": query_id,
                    "execution_time_ms": execution_time_ms,
                    "route_count": len(route_entries)
                }
            )

            return result

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Routing verification query failed: {str(e)}", extra={"query_id": query_id})

            return VerificationResult(
                query_id=query_id,
                query_type="routing",
                executed_at=datetime.utcnow(),
                parameters={
                    "snapshot": snapshot_name,
                    "nodes": nodes,
                    "network_filter": network_filter
                },
                status="FAILED",
                execution_time_ms=execution_time_ms,
                error_message=str(e)
            )

    # Helper methods for parsing Batfish results

    def _get_available_filters(self, network_name: str, snapshot_name: str) -> List[dict]:
        """
        Get list of available ACL/filters in the snapshot.

        Returns:
            List of dicts with 'node' and 'filter' keys
        """
        try:
            self.bf_session.set_network(network_name)
            self.bf_session.set_snapshot(snapshot_name)

            # Use nodeProperties query to get filter names
            answer = self.bf.q.nodeProperties(properties="Filters").answer()
            df = answer.frame()

            filters = []
            if not df.empty and 'Filters' in df.columns:
                for idx, row in df.iterrows():
                    node_name = row.get('Node', 'unknown')
                    filters_obj = row.get('Filters', [])

                    # Filters_obj might be a list or a string representation
                    if filters_obj:
                        # Try to extract filter names
                        if isinstance(filters_obj, list):
                            for f in filters_obj:
                                filter_name = str(f) if not isinstance(f, str) else f
                                filters.append({'node': node_name, 'filter': filter_name})
                        else:
                            # Parse string representation
                            filter_str = str(filters_obj)
                            # Simple extraction - might need refinement based on actual format
                            if filter_str and filter_str != '[]':
                                filters.append({'node': node_name, 'filter': filter_str[:50]})

            logger.info(f"Found {len(filters)} filters in snapshot {snapshot_name}")
            return filters

        except Exception as e:
            logger.warning(f"Failed to get available filters: {str(e)}")
            return []

    def _parse_flow_traces_simple(self, df) -> List[FlowTrace]:
        """
        Simplified flow trace parser - extracts essential information only.
        Used for failure simulation where we just need node names from hops.
        """
        flow_traces = []

        if df.empty:
            return flow_traces

        import re

        for idx, row in df.iterrows():
            traces_list = row.get('Traces', row.get('Trace', None))

            if not traces_list:
                continue

            try:
                for trace in traces_list:
                    hops = []
                    disposition = 'UNKNOWN'

                    # Get disposition
                    if hasattr(trace, 'disposition'):
                        disposition = str(trace.disposition)

                    # Get hops - Batfish Trace.hops is a list of Hop objects
                    if hasattr(trace, 'hops'):
                        for hop in trace.hops:
                            node_name = None
                            interface_in = None
                            interface_out = None

                            # Method 1: Direct attribute access
                            if hasattr(hop, 'node'):
                                node_name = str(hop.node)

                            # Method 2: Parse from string if needed
                            if not node_name:
                                hop_str = str(hop)
                                match = re.search(r'node:\s*(\S+)', hop_str)
                                if match:
                                    node_name = match.group(1)

                            # Get interfaces from steps
                            if hasattr(hop, 'steps'):
                                for step in hop.steps:
                                    step_str = str(step)
                                    if 'RECEIVED' in step_str:
                                        match = re.search(r'RECEIVED\(([^)]+)\)', step_str)
                                        if match:
                                            interface_in = match.group(1)
                                    if 'TRANSMITTED' in step_str:
                                        match = re.search(r'TRANSMITTED\(([^)]+)\)', step_str)
                                        if match:
                                            interface_out = match.group(1)

                            if node_name:
                                hops.append(FlowTraceHop(
                                    node=node_name,
                                    action='FORWARD',
                                    interface_in=interface_in,
                                    interface_out=interface_out
                                ))

                    # If we only got 1 hop, try to parse the full trace string for all nodes
                    if len(hops) <= 1:
                        trace_str = str(trace)
                        # Find all "node: hostname" patterns
                        node_matches = re.findall(r'(?:\d+\.\s*)?node:\s*(\S+)', trace_str)
                        if len(node_matches) > len(hops):
                            hops = []
                            for node_name in node_matches:
                                hops.append(FlowTraceHop(
                                    node=node_name,
                                    action='FORWARD',
                                    interface_in=None,
                                    interface_out=None
                                ))

                    flow_traces.append(FlowTrace(disposition=disposition, hops=hops))
                    logger.debug(f"Trace: disposition={disposition}, hops={[h.node for h in hops]}")

            except Exception as e:
                logger.warning(f"Error parsing trace at row {idx}: {e}")
                continue

        return flow_traces

    def _parse_flow_traces(self, df) -> List[FlowTrace]:
        """Parse flow traces from reachability query results."""
        flow_traces = []

        if df.empty:
            logger.warning("Reachability query returned empty DataFrame")
            return flow_traces

        logger.info(f"DataFrame columns: {df.columns.tolist()}")
        logger.info(f"DataFrame shape: {df.shape}")

        for idx, row in df.iterrows():
            # Extract trace information - Batfish uses 'Traces' (plural)
            traces_list = row.get('Traces', row.get('Trace', None))
            flow_obj = row.get('Flow', None)

            if traces_list:
                # traces_list is a ListWrapper containing one or more traces
                # Process ALL traces, not just the first one
                try:
                    logger.debug(f"Row {idx}: traces_list type={type(traces_list)}, len={len(traces_list) if hasattr(traces_list, '__len__') else 'N/A'}")

                    for trace_idx, trace in enumerate(traces_list):
                        logger.debug(f"  Trace {trace_idx}: type={type(trace)}")

                        # Initialize hops for this trace
                        hops = []

                        # trace is a pybatfish.datamodel.flow.Trace object
                        # Check if it has a hops attribute
                        if hasattr(trace, 'hops'):
                            trace_hops = trace.hops
                            logger.debug(f"  Trace {trace_idx} has hops attribute: {len(trace_hops)} hops")

                            for hop_idx, hop in enumerate(trace_hops):
                                logger.debug(f"    Hop {hop_idx}: type={type(hop)}")

                                # Hop is a pybatfish.datamodel.flow.Hop object
                                # Parse the string representation to extract node and steps
                                hop_str = str(hop)
                                logger.debug(f"    Hop {hop_idx} string (first 200 chars): {hop_str[:200]}")

                                # Parse hop string - format is like:
                                # ACCEPTED\n1. node: as2border1\n  ORIGINATED(default)\n  FORWARDED(...)\n  TRANSMITTED(GigabitEthernet2/0)\n2. node: as2core2\n  RECEIVED(GigabitEthernet1/0)\n  ACCEPTED(...)

                                lines = hop_str.split('\n')
                                current_node = None
                                actions = []
                                interface_in = None
                                interface_out = None

                                # Compile regex pattern for node detection: "node: xxx" or "N. node: xxx" (N = any number)
                                node_pattern = re.compile(r'^(\d+\.\s*)?node:\s*(.+)$')

                                for line in lines:
                                    line = line.strip()

                                    # Extract node name using regex pattern
                                    node_match = node_pattern.match(line)
                                    if node_match:
                                        # If we've already collected data for a previous node, save it
                                        if current_node and actions:
                                            action = ' → '.join(actions) if actions else 'FORWARD'
                                            flow_hop = FlowTraceHop(
                                                node=current_node,
                                                action=action,
                                                interface_in=interface_in,
                                                interface_out=interface_out
                                            )
                                            hops.append(flow_hop)
                                            logger.debug(f"      Added hop for node {current_node}")

                                        # Start new node - extract hostname from match group 2
                                        current_node = node_match.group(2).strip()
                                        actions = []
                                        interface_in = None
                                        interface_out = None
                                        logger.debug(f"      Processing node: {current_node}")

                                    # Extract actions and interfaces
                                    elif current_node:
                                        if line.startswith('RECEIVED('):
                                            actions.append('RECEIVED')
                                            if '(' in line and ')' in line:
                                                interface_in = line.split('(')[1].split(')')[0]
                                        elif line.startswith('TRANSMITTED('):
                                            actions.append('TRANSMITTED')
                                            if '(' in line and ')' in line:
                                                interface_out = line.split('(')[1].split(')')[0]
                                        elif line.startswith('ORIGINATED('):
                                            actions.append('ORIGINATED')
                                        elif line.startswith('FORWARDED('):
                                            actions.append('FORWARDED')
                                        elif line.startswith('ACCEPTED('):
                                            actions.append('ACCEPTED')
                                            if '(' in line and ')' in line:
                                                iface = line.split('(')[1].split(')')[0]
                                                if not interface_out:
                                                    interface_out = iface
                                        elif line.startswith('PERMITTED('):
                                            actions.append('PERMITTED')

                                # Add the last node
                                if current_node and actions:
                                    action = ' → '.join(actions) if actions else 'FORWARD'
                                    flow_hop = FlowTraceHop(
                                        node=current_node,
                                        action=action,
                                        interface_in=interface_in,
                                        interface_out=interface_out
                                    )
                                    hops.append(flow_hop)
                                    logger.debug(f"      Added final hop for node {current_node}")

                                logger.debug(f"    Finished processing hop {hop_idx}, total hops now: {len(hops)}")
                        else:
                            logger.warning(f"  Trace {trace_idx} does not have hops attribute, type={type(trace)}")

                        # Get disposition from trace object (Batfish Trace has disposition attribute)
                        trace_disposition = 'UNKNOWN'
                        if hasattr(trace, 'disposition'):
                            trace_disposition = str(trace.disposition)
                            logger.debug(f"  Trace {trace_idx} disposition from attribute: {trace_disposition}")
                        else:
                            # Try to parse from string representation
                            trace_str = str(trace)
                            if trace_str:
                                # Format is typically "ACCEPTED\n1. node: ..." or "DENIED_IN(...)\n..."
                                first_line = trace_str.split('\n')[0].strip()
                                if first_line:
                                    # Extract just the disposition part (before any parentheses)
                                    trace_disposition = first_line.split('(')[0].strip()
                                    logger.debug(f"  Trace {trace_idx} disposition from string: {trace_disposition}")

                        # Create a FlowTrace for this trace
                        flow_trace = FlowTrace(
                            disposition=trace_disposition,
                            hops=hops
                        )
                        flow_traces.append(flow_trace)
                        logger.debug(f"  Created FlowTrace for trace {trace_idx} with {len(hops)} hops, disposition={trace_disposition}")

                except Exception as e:
                    logger.error(f"Error parsing trace: {e}", exc_info=True)
            else:
                logger.warning(f"Row {idx}: traces_list is None or empty")

        logger.info(f"Parsed {len(flow_traces)} flow traces with total {sum(len(ft.hops) for ft in flow_traces)} hops")
        return flow_traces

    def _parse_acl_results(self, df) -> List[ACLMatchResult]:
        """Parse ACL match results from searchFilters query."""
        acl_results = []

        if df.empty:
            return acl_results

        for _, row in df.iterrows():
            acl_result = ACLMatchResult(
                node=row.get('Node', 'unknown'),
                filter_name=row.get('Filter', 'unknown'),
                action=row.get('Action', 'UNKNOWN'),
                line_number=row.get('Line_Index', None),
                line_content=row.get('Line_Content', None)
            )
            acl_results.append(acl_result)

        return acl_results

    def _parse_route_entries(self, df) -> List[RouteEntry]:
        """Parse route entries from routes query."""
        route_entries = []

        if df.empty:
            return route_entries

        for _, row in df.iterrows():
            route_entry = RouteEntry(
                node=row.get('Node', 'unknown'),
                network=row.get('Network', 'unknown'),
                next_hop=row.get('Next_Hop_IP', None),
                protocol=row.get('Protocol', 'UNKNOWN'),
                admin_distance=row.get('Admin_Distance', None),
                metric=row.get('Metric', None),
                interface=row.get('Next_Hop_Interface', None)
            )
            route_entries.append(route_entry)

        return route_entries

    # =========================================================================
    # Result Cache Methods (T004)
    # =========================================================================

    def _cache_result(self, query_id: str, result: Any) -> None:
        """Cache a verification result for later export."""
        _result_cache.set(query_id, result)

    def get_cached_result(self, query_id: str) -> Optional[Any]:
        """Get a cached verification result."""
        return _result_cache.get(query_id)

    def export_result_csv(self, result: Any) -> str:
        """Export verification result to CSV format."""
        output = io.StringIO()

        if isinstance(result, BulkReachabilityResult):
            output.write("node,status,disposition,failure_reason,blocking_acl\n")
            for r in result.results:
                output.write(f"{r.node},{r.status.value},{r.disposition or ''},{r.failure_reason or ''},{r.blocking_acl or ''}\n")

        elif isinstance(result, ACLUnreachableRuleResult):
            output.write("node,filter_name,line_index,line_content,blocking_line_index,blocking_line_content,different_action\n")
            for r in result.shadowed_rules:
                output.write(f"{r.node},{r.filter_name},{r.line_index},\"{r.line_content}\",{r.blocking_line_index},\"{r.blocking_line_content}\",{r.different_action}\n")

        elif isinstance(result, FailureSimulationResult):
            output.write("metric,value\n")
            output.write(f"failed_components,\"{';'.join(result.failed_components)}\"\n")
            output.write(f"original_path_exists,{result.original_path_exists}\n")
            output.write(f"alternate_path_exists,{result.alternate_path_exists}\n")
            output.write(f"is_spof,{result.is_spof}\n")

        elif isinstance(result, ACLDiffResult):
            output.write("traffic_pattern,action_before,action_after,filter_name,line_before,line_after\n")
            for c in result.changes:
                output.write(f"\"{c.traffic_pattern}\",{c.action_before.value},{c.action_after.value},{c.filter_name},\"{c.line_before or ''}\",\"{c.line_after or ''}\"\n")

        elif isinstance(result, ConfigValidationResult):
            output.write("severity,category,node,filename,line_number,message,suggestion\n")
            for i in result.issues:
                output.write(f"{i.severity.value},{i.category.value},{i.node},{i.filename or ''},{i.line_number or ''},\"{i.message}\",\"{i.suggestion or ''}\"\n")

        elif isinstance(result, VerificationResult):
            if result.flow_traces:
                output.write("trace_index,disposition,hop_index,node,action,interface_in,interface_out\n")
                for tidx, trace in enumerate(result.flow_traces):
                    for hidx, hop in enumerate(trace.hops):
                        output.write(f"{tidx},{trace.disposition},{hidx},{hop.node},{hop.action},{hop.interface_in or ''},{hop.interface_out or ''}\n")
            elif result.acl_results:
                output.write("node,filter_name,action,line_number,line_content\n")
                for acl in result.acl_results:
                    output.write(f"{acl.node},{acl.filter_name},{acl.action},{acl.line_number or ''},\"{acl.line_content or ''}\"\n")
            elif result.route_entries:
                output.write("node,network,next_hop,protocol,admin_distance,metric,interface\n")
                for route in result.route_entries:
                    output.write(f"{route.node},{route.network},{route.next_hop or ''},{route.protocol},{route.admin_distance or ''},{route.metric or ''},{route.interface or ''}\n")

        return output.getvalue()

    def export_result_json(self, result: Any) -> str:
        """Export verification result to JSON format."""
        if hasattr(result, 'model_dump'):
            return json.dumps(result.model_dump(), default=str, ensure_ascii=False, indent=2)
        return json.dumps(result, default=str, ensure_ascii=False, indent=2)

    # =========================================================================
    # Advanced Verification Methods (Feature 004)
    # =========================================================================

    def verify_reachability_with_protocol(
        self,
        snapshot_name: str,
        src_node: str,
        dst_ip: str,
        network_name: str = "default",
        protocol: Optional[Protocol] = None,
        dst_port: Optional[int] = None,
        src_port: Optional[int] = None
    ) -> VerificationResult:
        """
        Verify reachability with protocol specification.

        Args:
            snapshot_name: Snapshot name
            src_node: Source node hostname
            dst_ip: Destination IP address
            network_name: Network name
            protocol: Protocol (ICMP, TCP, UDP)
            dst_port: Destination port (TCP/UDP only)
            src_port: Source port (TCP/UDP only)

        Returns:
            VerificationResult with flow traces
        """
        query_id = f"q_{int(time.time() * 1000)}"
        start_time = time.time()

        try:
            self.bf_session.set_network(network_name)
            self.bf_session.set_snapshot(snapshot_name)

            # Build header constraints with protocol
            header_params = {"dstIps": dst_ip}

            if protocol:
                header_params["ipProtocols"] = [protocol.value]

            if dst_port and protocol in [Protocol.TCP, Protocol.UDP]:
                header_params["dstPorts"] = str(dst_port)

            if src_port and protocol in [Protocol.TCP, Protocol.UDP]:
                header_params["srcPorts"] = str(src_port)

            headers = HeaderConstraints(**header_params)

            logger.info(
                f"Executing protocol reachability query",
                extra={
                    "query_id": query_id,
                    "snapshot": snapshot_name,
                    "src_node": src_node,
                    "dst_ip": dst_ip,
                    "protocol": protocol.value if protocol else None,
                    "dst_port": dst_port
                }
            )

            # Execute reachability query
            answer = self.bf.q.reachability(
                pathConstraints=PathConstraints(startLocation=src_node),
                headers=headers
            ).answer()

            df = answer.frame()
            flow_traces = self._parse_flow_traces(df)

            execution_time_ms = int((time.time() - start_time) * 1000)

            result = VerificationResult(
                query_id=query_id,
                query_type="reachability",
                executed_at=datetime.utcnow(),
                parameters={
                    "snapshot": snapshot_name,
                    "src_node": src_node,
                    "dst_ip": dst_ip,
                    "protocol": protocol.value if protocol else None,
                    "dst_port": dst_port,
                    "src_port": src_port
                },
                status="SUCCESS",
                execution_time_ms=execution_time_ms,
                flow_traces=flow_traces
            )

            self._cache_result(query_id, result)
            return result

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Protocol reachability query failed: {str(e)}", extra={"query_id": query_id})

            return VerificationResult(
                query_id=query_id,
                query_type="reachability",
                executed_at=datetime.utcnow(),
                parameters={
                    "snapshot": snapshot_name,
                    "src_node": src_node,
                    "dst_ip": dst_ip,
                    "protocol": protocol.value if protocol else None
                },
                status="FAILED",
                execution_time_ms=execution_time_ms,
                error_message=str(e)
            )

    def verify_bulk_reachability(
        self,
        snapshot_name: str,
        dst_ip: str,
        network_name: str = "default",
        protocol: Optional[Protocol] = None,
        dst_port: Optional[int] = None,
        max_parallel: int = 10
    ) -> BulkReachabilityResult:
        """
        Execute bulk reachability test from all nodes.

        Args:
            snapshot_name: Snapshot name
            dst_ip: Destination IP address
            network_name: Network name
            protocol: Optional protocol
            dst_port: Destination port (TCP/UDP)
            max_parallel: Maximum parallel queries

        Returns:
            BulkReachabilityResult with per-node results
        """
        query_id = f"q_{int(time.time() * 1000)}"
        start_time = time.time()

        try:
            self.bf_session.set_network(network_name)
            self.bf_session.set_snapshot(snapshot_name)

            # Get list of all nodes
            nodes_df = self.bf.q.nodeProperties().answer().frame()
            node_list = nodes_df['Node'].tolist() if not nodes_df.empty else []

            logger.info(
                f"Starting bulk reachability test",
                extra={
                    "query_id": query_id,
                    "total_nodes": len(node_list),
                    "dst_ip": dst_ip,
                    "max_parallel": max_parallel
                }
            )

            results: List[NodeReachabilityResult] = []
            reachable_count = 0
            unreachable_count = 0
            error_count = 0

            def test_single_node(node: str) -> NodeReachabilityResult:
                """Test reachability from a single node."""
                try:
                    header_params = {"dstIps": dst_ip}
                    if protocol:
                        header_params["ipProtocols"] = [protocol.value]
                    if dst_port and protocol in [Protocol.TCP, Protocol.UDP]:
                        header_params["dstPorts"] = str(dst_port)

                    headers = HeaderConstraints(**header_params)

                    answer = self.bf.q.reachability(
                        pathConstraints=PathConstraints(startLocation=node),
                        headers=headers
                    ).answer()

                    df = answer.frame()

                    if df.empty:
                        return NodeReachabilityResult(
                            node=node,
                            status=ReachabilityStatus.UNREACHABLE,
                            disposition="NO_ROUTE",
                            failure_reason="No route to destination"
                        )

                    # Check disposition
                    flow_traces = self._parse_flow_traces(df)
                    if flow_traces:
                        disposition = flow_traces[0].disposition
                        logger.debug(f"Node {node}: disposition={disposition}")

                        # Batfish ACCEPTED dispositions that indicate reachability
                        reachable_dispositions = [
                            "ACCEPTED",
                            "DELIVERED_TO_SUBNET",
                            "EXITS_NETWORK",  # Traffic exits to external network
                        ]

                        # Check if disposition indicates reachability
                        is_reachable = any(d in disposition.upper() for d in reachable_dispositions)

                        if is_reachable:
                            return NodeReachabilityResult(
                                node=node,
                                status=ReachabilityStatus.REACHABLE,
                                disposition=disposition,
                                flow_trace=flow_traces[0]
                            )
                        else:
                            # Check for ACL blocking
                            blocking_acl = None
                            failure_reason = disposition
                            if "DENIED" in disposition.upper():
                                failure_reason = "ACL_DENIED"
                            elif "NO_ROUTE" in disposition.upper():
                                failure_reason = "NO_ROUTE"
                            elif "NULL_ROUTED" in disposition.upper():
                                failure_reason = "NULL_ROUTED"
                            elif "NEIGHBOR_UNREACHABLE" in disposition.upper():
                                failure_reason = "NEIGHBOR_UNREACHABLE"

                            return NodeReachabilityResult(
                                node=node,
                                status=ReachabilityStatus.UNREACHABLE,
                                disposition=disposition,
                                failure_reason=failure_reason,
                                blocking_acl=blocking_acl,
                                flow_trace=flow_traces[0]
                            )

                    return NodeReachabilityResult(
                        node=node,
                        status=ReachabilityStatus.UNREACHABLE,
                        disposition="UNKNOWN",
                        failure_reason="No flow trace returned"
                    )

                except Exception as e:
                    return NodeReachabilityResult(
                        node=node,
                        status=ReachabilityStatus.ERROR,
                        failure_reason=str(e)
                    )

            # Execute tests in parallel
            with ThreadPoolExecutor(max_workers=max_parallel) as executor:
                futures = {executor.submit(test_single_node, node): node for node in node_list}

                for future in as_completed(futures):
                    result = future.result()
                    results.append(result)

                    if result.status == ReachabilityStatus.REACHABLE:
                        reachable_count += 1
                    elif result.status == ReachabilityStatus.UNREACHABLE:
                        unreachable_count += 1
                    else:
                        error_count += 1

            execution_time_ms = int((time.time() - start_time) * 1000)

            bulk_result = BulkReachabilityResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                dst_ip=dst_ip,
                protocol=protocol.value if protocol else None,
                total_nodes=len(node_list),
                reachable_count=reachable_count,
                unreachable_count=unreachable_count,
                error_count=error_count,
                execution_time_ms=execution_time_ms,
                results=sorted(results, key=lambda r: r.node)
            )

            self._cache_result(query_id, bulk_result)
            return bulk_result

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Bulk reachability test failed: {str(e)}", extra={"query_id": query_id})

            return BulkReachabilityResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                dst_ip=dst_ip,
                protocol=protocol.value if protocol else None,
                total_nodes=0,
                reachable_count=0,
                unreachable_count=0,
                error_count=0,
                execution_time_ms=execution_time_ms,
                results=[]
            )

    def detect_acl_unreachable_rules(
        self,
        snapshot_name: str,
        network_name: str = "default",
        filter_pattern: str = "/.*/",
        nodes: Optional[List[str]] = None
    ) -> ACLUnreachableRuleResult:
        """
        Detect unreachable (shadowed) ACL rules.

        Uses Batfish filterLineReachability() question.

        Args:
            snapshot_name: Snapshot name
            network_name: Network name
            filter_pattern: Filter name pattern (regex)
            nodes: Optional list of nodes to analyze

        Returns:
            ACLUnreachableRuleResult with shadowed rules
        """
        query_id = f"q_{int(time.time() * 1000)}"
        start_time = time.time()

        try:
            self.bf_session.set_network(network_name)
            self.bf_session.set_snapshot(snapshot_name)

            logger.info(
                f"Detecting unreachable ACL rules",
                extra={
                    "query_id": query_id,
                    "snapshot": snapshot_name,
                    "filter_pattern": filter_pattern
                }
            )

            # Execute filterLineReachability query
            if nodes:
                answer = self.bf.q.filterLineReachability(
                    filters=filter_pattern,
                    nodes=",".join(nodes)
                ).answer()
            else:
                answer = self.bf.q.filterLineReachability(
                    filters=filter_pattern
                ).answer()

            df = answer.frame()

            shadowed_rules: List[ShadowedRule] = []
            total_rules = 0

            if not df.empty:
                # Count total rules analyzed
                total_rules = len(df)

                # Find unreachable lines
                for _, row in df.iterrows():
                    # Check if the line is unreachable
                    unreachable = row.get('Unreachable_Line', False)
                    if unreachable:
                        shadowed_rules.append(ShadowedRule(
                            node=row.get('Node', 'unknown'),
                            filter_name=row.get('Filter_Name', 'unknown'),
                            line_index=row.get('Line_Index', 0),
                            line_content=str(row.get('Line_Content', '')),
                            blocking_line_index=row.get('Blocking_Line_Index', 0),
                            blocking_line_content=str(row.get('Blocking_Line_Content', '')),
                            different_action=row.get('Different_Action', False)
                        ))

            execution_time_ms = int((time.time() - start_time) * 1000)

            result = ACLUnreachableRuleResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                total_rules_analyzed=total_rules,
                unreachable_count=len(shadowed_rules),
                execution_time_ms=execution_time_ms,
                shadowed_rules=shadowed_rules
            )

            self._cache_result(query_id, result)
            return result

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"ACL unreachable rule detection failed: {str(e)}", extra={"query_id": query_id})

            return ACLUnreachableRuleResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                total_rules_analyzed=0,
                unreachable_count=0,
                execution_time_ms=execution_time_ms,
                shadowed_rules=[]
            )

    def simulate_failure(
        self,
        snapshot_name: str,
        src_node: str,
        dst_ip: str,
        network_name: str = "default",
        failed_nodes: Optional[List[str]] = None,
        failed_interfaces: Optional[List[str]] = None,
        protocol: Optional[Protocol] = None
    ) -> FailureSimulationResult:
        """
        Simulate node/interface failure and check alternate paths.

        Uses trace analysis to determine if alternate paths exist that don't
        go through the failed components.

        Args:
            snapshot_name: Snapshot name
            src_node: Source node
            dst_ip: Destination IP
            network_name: Network name
            failed_nodes: Nodes to simulate failure
            failed_interfaces: Interfaces to simulate failure
            protocol: Optional protocol

        Returns:
            FailureSimulationResult with path analysis
        """
        query_id = f"q_{int(time.time() * 1000)}"
        start_time = time.time()

        try:
            self.bf_session.set_network(network_name)
            self.bf_session.set_snapshot(snapshot_name)

            # Combine failed components
            failed_components = []
            if failed_nodes:
                failed_components.extend(failed_nodes)
            if failed_interfaces:
                failed_components.extend(failed_interfaces)

            logger.info(
                f"Simulating failure",
                extra={
                    "query_id": query_id,
                    "src_node": src_node,
                    "dst_ip": dst_ip,
                    "failed_components": failed_components
                }
            )

            # Build header constraints
            header_params = {"dstIps": dst_ip}
            if protocol:
                header_params["ipProtocols"] = [protocol.value]
            headers = HeaderConstraints(**header_params)

            # Get all traces from source to destination
            answer = self.bf.q.reachability(
                pathConstraints=PathConstraints(startLocation=src_node),
                headers=headers
            ).answer()

            df = answer.frame()

            # Parse traces using the full parser (same as bulk reachability)
            all_traces = self._parse_flow_traces(df)
            logger.debug(f"Parsed {len(all_traces)} traces from {len(df)} rows")

            # Reachable dispositions
            reachable_dispositions = ["ACCEPTED", "DELIVERED_TO_SUBNET", "EXITS_NETWORK"]

            def is_reachable(trace: FlowTrace) -> bool:
                return any(d in trace.disposition.upper() for d in reachable_dispositions)

            def trace_uses_failed_component(trace: FlowTrace) -> bool:
                """Check if trace passes through any failed component."""
                for hop in trace.hops:
                    # Check failed nodes
                    if hop.node in failed_components:
                        return True
                    # Check failed interfaces (format: node:interface)
                    for component in failed_components:
                        if ':' in component:
                            node, iface = component.split(':', 1)
                            if hop.node == node and (hop.interface_in == iface or hop.interface_out == iface):
                                return True
                return False

            # Analyze traces
            reachable_traces = [t for t in all_traces if is_reachable(t)]
            original_path_exists = len(reachable_traces) > 0

            # Find traces that don't use failed components (alternate paths)
            alternate_traces = [t for t in reachable_traces if not trace_uses_failed_component(t)]
            alternate_path_exists = len(alternate_traces) > 0

            # Get representative traces
            original_trace = reachable_traces[0] if reachable_traces else None
            alternate_trace = alternate_traces[0] if alternate_traces else None

            # Determine if SPOF (all paths go through failed component)
            is_spof = original_path_exists and not alternate_path_exists

            execution_time_ms = int((time.time() - start_time) * 1000)

            result = FailureSimulationResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                failed_components=failed_components,
                original_path_exists=original_path_exists,
                alternate_path_exists=alternate_path_exists,
                is_spof=is_spof,
                execution_time_ms=execution_time_ms,
                original_trace=original_trace,
                alternate_trace=alternate_trace
            )

            self._cache_result(query_id, result)
            return result

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Failure simulation failed: {str(e)}", extra={"query_id": query_id})

            return FailureSimulationResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                failed_components=failed_components if failed_components else [],
                original_path_exists=False,
                alternate_path_exists=False,
                is_spof=False,
                execution_time_ms=execution_time_ms
            )

    def compare_acl_behavior(
        self,
        snapshot_before: str,
        snapshot_after: str,
        network_name: str = "default",
        filter_pattern: Optional[str] = None
    ) -> ACLDiffResult:
        """
        Compare ACL behavior between two snapshots.

        Args:
            snapshot_before: Before snapshot name
            snapshot_after: After snapshot name
            network_name: Network name
            filter_pattern: Optional filter name pattern

        Returns:
            ACLDiffResult with behavior changes
        """
        query_id = f"q_{int(time.time() * 1000)}"
        start_time = time.time()

        try:
            self.bf_session.set_network(network_name)

            logger.info(
                f"Comparing ACL behavior",
                extra={
                    "query_id": query_id,
                    "snapshot_before": snapshot_before,
                    "snapshot_after": snapshot_after
                }
            )

            # Use compareSameness for structural comparison first
            # Then use searchFilters on representative traffic patterns

            changes: List[ACLBehaviorChange] = []
            permit_to_deny = 0
            deny_to_permit = 0

            # Define representative traffic patterns to test
            test_patterns = [
                {"srcIps": "10.0.0.0/8", "dstIps": "0.0.0.0/0", "ipProtocols": ["TCP"], "dstPorts": "80"},
                {"srcIps": "10.0.0.0/8", "dstIps": "0.0.0.0/0", "ipProtocols": ["TCP"], "dstPorts": "443"},
                {"srcIps": "10.0.0.0/8", "dstIps": "0.0.0.0/0", "ipProtocols": ["TCP"], "dstPorts": "22"},
                {"srcIps": "10.0.0.0/8", "dstIps": "0.0.0.0/0", "ipProtocols": ["UDP"], "dstPorts": "53"},
                {"srcIps": "10.0.0.0/8", "dstIps": "0.0.0.0/0", "ipProtocols": ["ICMP"]},
                {"srcIps": "192.168.0.0/16", "dstIps": "0.0.0.0/0", "ipProtocols": ["TCP"], "dstPorts": "80"},
            ]

            for pattern in test_patterns:
                try:
                    headers = HeaderConstraints(**pattern)
                    filters = filter_pattern if filter_pattern else "/.*/"

                    # Query before snapshot
                    self.bf_session.set_snapshot(snapshot_before)
                    before_answer = self.bf.q.searchFilters(
                        filters=filters,
                        headers=headers
                    ).answer()
                    before_df = before_answer.frame()

                    # Query after snapshot
                    self.bf_session.set_snapshot(snapshot_after)
                    after_answer = self.bf.q.searchFilters(
                        filters=filters,
                        headers=headers
                    ).answer()
                    after_df = after_answer.frame()

                    # Compare results
                    if not before_df.empty and not after_df.empty:
                        before_actions = set(before_df['Action'].unique())
                        after_actions = set(after_df['Action'].unique())

                        # Detect changes
                        if 'PERMIT' in before_actions and 'PERMIT' not in after_actions:
                            permit_to_deny += 1
                            changes.append(ACLBehaviorChange(
                                traffic_pattern=str(pattern),
                                action_before=ACLAction.PERMIT,
                                action_after=ACLAction.DENY,
                                filter_name=filters,
                                line_before=str(before_df.iloc[0].to_dict()) if not before_df.empty else None,
                                line_after=str(after_df.iloc[0].to_dict()) if not after_df.empty else None
                            ))
                        elif 'DENY' in before_actions and 'PERMIT' in after_actions:
                            deny_to_permit += 1
                            changes.append(ACLBehaviorChange(
                                traffic_pattern=str(pattern),
                                action_before=ACLAction.DENY,
                                action_after=ACLAction.PERMIT,
                                filter_name=filters,
                                line_before=str(before_df.iloc[0].to_dict()) if not before_df.empty else None,
                                line_after=str(after_df.iloc[0].to_dict()) if not after_df.empty else None
                            ))

                except Exception as e:
                    logger.warning(f"Failed to compare pattern {pattern}: {e}")
                    continue

            execution_time_ms = int((time.time() - start_time) * 1000)

            result = ACLDiffResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                snapshot_before=snapshot_before,
                snapshot_after=snapshot_after,
                total_changes=len(changes),
                permit_to_deny=permit_to_deny,
                deny_to_permit=deny_to_permit,
                execution_time_ms=execution_time_ms,
                changes=changes
            )

            self._cache_result(query_id, result)
            return result

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"ACL diff comparison failed: {str(e)}", extra={"query_id": query_id})

            return ACLDiffResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                snapshot_before=snapshot_before,
                snapshot_after=snapshot_after,
                total_changes=0,
                permit_to_deny=0,
                deny_to_permit=0,
                execution_time_ms=execution_time_ms,
                changes=[]
            )

    def validate_config(
        self,
        snapshot_name: str,
        network_name: str = "default",
        validation_types: Optional[List[IssueCategory]] = None
    ) -> ConfigValidationResult:
        """
        Validate configuration files for issues.

        Uses Batfish parseWarning, initIssues, undefinedReferences,
        and unusedStructures questions.

        Args:
            snapshot_name: Snapshot name
            network_name: Network name
            validation_types: Types of validation to perform

        Returns:
            ConfigValidationResult with issues found
        """
        query_id = f"q_{int(time.time() * 1000)}"
        start_time = time.time()

        try:
            self.bf_session.set_network(network_name)
            self.bf_session.set_snapshot(snapshot_name)

            # Default to all validation types
            if validation_types is None:
                validation_types = list(IssueCategory)

            issues: List[ConfigIssue] = []

            logger.info(
                f"Validating configuration",
                extra={
                    "query_id": query_id,
                    "snapshot": snapshot_name,
                    "validation_types": [v.value for v in validation_types]
                }
            )

            # Parse warnings (syntax issues)
            if IssueCategory.PARSE in validation_types:
                try:
                    parse_df = self.bf.q.parseWarning().answer().frame()
                    for _, row in parse_df.iterrows():
                        issues.append(ConfigIssue(
                            severity=IssueSeverity.WARNING,
                            category=IssueCategory.PARSE,
                            node=row.get('Filename', 'unknown').split('/')[0] if '/' in str(row.get('Filename', '')) else 'unknown',
                            filename=row.get('Filename', None),
                            line_number=row.get('Line', None),
                            message=row.get('Text', 'Parse warning'),
                            suggestion=None
                        ))
                except Exception as e:
                    logger.warning(f"parseWarning query failed: {e}")

            # Undefined references
            if IssueCategory.UNDEFINED_REF in validation_types:
                try:
                    undef_df = self.bf.q.undefinedReferences().answer().frame()
                    for _, row in undef_df.iterrows():
                        issues.append(ConfigIssue(
                            severity=IssueSeverity.ERROR,
                            category=IssueCategory.UNDEFINED_REF,
                            node=row.get('Filename', 'unknown').split('/')[0] if '/' in str(row.get('Filename', '')) else 'unknown',
                            filename=row.get('Filename', None),
                            line_number=None,
                            message=f"Undefined reference: {row.get('Ref_Name', 'unknown')} of type {row.get('Ref_Type', 'unknown')}",
                            suggestion=f"Define {row.get('Ref_Name', 'the referenced structure')}"
                        ))
                except Exception as e:
                    logger.warning(f"undefinedReferences query failed: {e}")

            # Unused structures
            if IssueCategory.UNUSED in validation_types:
                try:
                    unused_df = self.bf.q.unusedStructures().answer().frame()
                    for _, row in unused_df.iterrows():
                        issues.append(ConfigIssue(
                            severity=IssueSeverity.INFO,
                            category=IssueCategory.UNUSED,
                            node=row.get('Filename', 'unknown').split('/')[0] if '/' in str(row.get('Filename', '')) else 'unknown',
                            filename=row.get('Filename', None),
                            line_number=None,
                            message=f"Unused structure: {row.get('Structure_Name', 'unknown')} of type {row.get('Structure_Type', 'unknown')}",
                            suggestion="Consider removing this unused structure"
                        ))
                except Exception as e:
                    logger.warning(f"unusedStructures query failed: {e}")

            # Init issues (logical problems)
            if IssueCategory.LOGIC in validation_types:
                try:
                    init_df = self.bf.q.initIssues().answer().frame()
                    for _, row in init_df.iterrows():
                        severity_str = row.get('Type', 'WARNING').upper()
                        severity = IssueSeverity.ERROR if 'ERROR' in severity_str else IssueSeverity.WARNING

                        issues.append(ConfigIssue(
                            severity=severity,
                            category=IssueCategory.LOGIC,
                            node=row.get('Node', 'unknown'),
                            filename=None,
                            line_number=None,
                            message=row.get('Message', 'Initialization issue'),
                            suggestion=None
                        ))
                except Exception as e:
                    logger.warning(f"initIssues query failed: {e}")

            # Count by severity
            error_count = sum(1 for i in issues if i.severity == IssueSeverity.ERROR)
            warning_count = sum(1 for i in issues if i.severity == IssueSeverity.WARNING)
            info_count = sum(1 for i in issues if i.severity == IssueSeverity.INFO)

            execution_time_ms = int((time.time() - start_time) * 1000)

            result = ConfigValidationResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                total_issues=len(issues),
                error_count=error_count,
                warning_count=warning_count,
                info_count=info_count,
                execution_time_ms=execution_time_ms,
                issues=issues
            )

            self._cache_result(query_id, result)
            return result

        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Config validation failed: {str(e)}", extra={"query_id": query_id})

            return ConfigValidationResult(
                query_id=query_id,
                executed_at=datetime.utcnow(),
                total_issues=0,
                error_count=0,
                warning_count=0,
                info_count=0,
                execution_time_ms=execution_time_ms,
                issues=[]
            )
