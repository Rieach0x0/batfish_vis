"""
Verification service for network configuration validation.

Uses Batfish questions to execute verification queries including
reachability analysis, ACL testing, and routing table inspection.
"""

import logging
import re
import time
import uuid
from typing import List, Dict, Optional, Any
from datetime import datetime

from pybatfish.client.session import Session
from pybatfish.datamodel import HeaderConstraints
from pybatfish.datamodel.flow import PathConstraints

from ..models.verification import (
    VerificationResult,
    FlowTrace,
    FlowTraceHop,
    ACLMatchResult,
    RouteEntry
)
from ..exceptions import BatfishException


logger = logging.getLogger(__name__)


class VerificationService:
    """
    Service for executing Batfish verification queries.

    Provides methods for reachability, ACL filtering, and routing validation.
    """

    def __init__(self, bf_session: Session):
        """
        Initialize verification service.

        Args:
            bf_session: Batfish session instance
        """
        self.bf_session = bf_session
        self.bf = bf_session  # Alias for query methods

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

            # Disposition comes from the Flow object or trace
            disposition = 'ACCEPTED'  # Default
            if flow_obj:
                disposition = str(flow_obj).split()[0] if hasattr(flow_obj, '__str__') else 'UNKNOWN'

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

                        # Create a FlowTrace for this trace
                        flow_trace = FlowTrace(
                            disposition=disposition,
                            hops=hops
                        )
                        flow_traces.append(flow_trace)
                        logger.debug(f"  Created FlowTrace for trace {trace_idx} with {len(hops)} hops")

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
