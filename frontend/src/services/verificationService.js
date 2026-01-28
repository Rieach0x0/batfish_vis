/**
 * Verification service for configuration validation API calls.
 *
 * Provides methods for executing Batfish verification queries including
 * reachability analysis, ACL testing, and routing validation.
 */

import apiClient from './apiClient.js';

const verificationService = {
  /**
   * Verify network reachability between source and destination IPs.
   *
   * @param {string} snapshot - Snapshot name
   * @param {string} srcIp - Source IP address
   * @param {string} dstIp - Destination IP address
   * @param {string} network - Network name (default: "default")
   * @param {string|null} srcNode - Optional source node hostname
   * @returns {Promise<Object>} Verification result with flow traces
   */
  async verifyReachability(snapshot, srcIp, dstIp, network = 'default', srcNode = null) {
    const body = {
      snapshot,
      network,
      src_ip: srcIp,
      dst_ip: dstIp
    };

    if (srcNode) {
      body.src_node = srcNode;
    }

    return await apiClient.post('/verification/reachability', body);
  },

  /**
   * Verify ACL/filter behavior for specified traffic.
   *
   * @param {string} snapshot - Snapshot name
   * @param {string} filterName - ACL/filter name or pattern
   * @param {string} srcIp - Source IP address
   * @param {string} dstIp - Destination IP address
   * @param {string} network - Network name (default: "default")
   * @param {string|null} protocol - Optional protocol (TCP, UDP, ICMP)
   * @returns {Promise<Object>} Verification result with ACL match results
   */
  async verifyACL(snapshot, filterName, srcIp, dstIp, network = 'default', protocol = null) {
    const body = {
      snapshot,
      network,
      filter_name: filterName,
      src_ip: srcIp,
      dst_ip: dstIp
    };

    if (protocol) {
      body.protocol = protocol.toUpperCase();
    }

    return await apiClient.post('/verification/acl', body);
  },

  /**
   * Verify routing table entries.
   *
   * @param {string} snapshot - Snapshot name
   * @param {string} network - Network name (default: "default")
   * @param {Array<string>|null} nodes - Optional list of node hostnames
   * @param {string|null} networkFilter - Optional network prefix filter (e.g., "10.0.0.0/8")
   * @returns {Promise<Object>} Verification result with route entries
   */
  async verifyRouting(snapshot, network = 'default', nodes = null, networkFilter = null) {
    const body = {
      snapshot,
      network
    };

    if (nodes && nodes.length > 0) {
      body.nodes = nodes;
    }

    if (networkFilter) {
      body.network_filter = networkFilter;
    }

    return await apiClient.post('/verification/routing', body);
  },

  // ============================================================================
  // Advanced Verification APIs (Feature 004)
  // ============================================================================

  /**
   * Verify protocol-specific reachability.
   *
   * @param {string} snapshot - Snapshot name
   * @param {string} srcNode - Source node hostname
   * @param {string} dstIp - Destination IP address
   * @param {string} network - Network name (default: "default")
   * @param {string|null} protocol - Protocol (ICMP, TCP, UDP)
   * @param {number|null} dstPort - Destination port (for TCP/UDP)
   * @param {number|null} srcPort - Source port (for TCP/UDP)
   * @returns {Promise<Object>} Verification result
   */
  async verifyProtocolReachability(snapshot, srcNode, dstIp, network = 'default', protocol = null, dstPort = null, srcPort = null) {
    const body = {
      snapshot,
      network,
      src_node: srcNode,
      dst_ip: dstIp
    };

    if (protocol) {
      body.protocol = protocol.toUpperCase();
    }
    if (dstPort) {
      body.dst_port = dstPort;
    }
    if (srcPort) {
      body.src_port = srcPort;
    }

    return await apiClient.post('/verification/reachability', body);
  },

  /**
   * Execute bulk reachability test from all nodes.
   *
   * @param {string} snapshot - Snapshot name
   * @param {string} dstIp - Destination IP address
   * @param {string} network - Network name (default: "default")
   * @param {string|null} protocol - Protocol (ICMP, TCP, UDP)
   * @param {number|null} dstPort - Destination port (for TCP/UDP)
   * @param {number} maxParallel - Maximum parallel queries (default: 10)
   * @returns {Promise<Object>} Bulk reachability result
   */
  async verifyBulkReachability(snapshot, dstIp, network = 'default', protocol = null, dstPort = null, maxParallel = 10) {
    const body = {
      snapshot,
      network,
      dst_ip: dstIp,
      max_parallel: maxParallel
    };

    if (protocol) {
      body.protocol = protocol.toUpperCase();
    }
    if (dstPort) {
      body.dst_port = dstPort;
    }

    return await apiClient.post('/verification/bulk-reachability', body);
  },

  /**
   * Detect unreachable ACL rules.
   *
   * @param {string} snapshot - Snapshot name
   * @param {string} network - Network name (default: "default")
   * @param {string} filterPattern - Filter name pattern (default: null for all)
   * @returns {Promise<Object>} ACL unreachable rule result
   */
  async detectACLUnreachableRules(snapshot, network = 'default', filterPattern = null) {
    const body = {
      snapshot,
      network
    };

    if (filterPattern) {
      body.filter_pattern = filterPattern;
    }

    return await apiClient.post('/verification/acl-unreachable', body);
  },

  /**
   * Simulate node/interface failure.
   *
   * @param {string} snapshot - Snapshot name
   * @param {string} srcNode - Source node
   * @param {string} dstIp - Destination IP
   * @param {string} network - Network name (default: "default")
   * @param {Array<string>|null} failedNodes - Nodes to fail
   * @param {Array<string>|null} failedInterfaces - Interfaces to fail
   * @param {string|null} protocol - Protocol
   * @returns {Promise<Object>} Failure simulation result
   */
  async simulateFailure(snapshot, srcNode, dstIp, network = 'default', failedNodes = null, failedInterfaces = null, protocol = null) {
    const body = {
      snapshot,
      network,
      src_node: srcNode,
      dst_ip: dstIp
    };

    if (failedNodes && failedNodes.length > 0) {
      body.failed_nodes = failedNodes;
    }
    if (failedInterfaces && failedInterfaces.length > 0) {
      body.failed_interfaces = failedInterfaces;
    }
    if (protocol) {
      body.protocol = protocol.toUpperCase();
    }

    return await apiClient.post('/verification/failure-simulation', body);
  },

  /**
   * Compare ACL behavior between two snapshots.
   *
   * @param {string} snapshotBefore - Before snapshot name
   * @param {string} snapshotAfter - After snapshot name
   * @param {string} network - Network name (default: "default")
   * @param {string|null} filterPattern - Filter name pattern
   * @returns {Promise<Object>} ACL diff result
   */
  async compareACLBehavior(snapshotBefore, snapshotAfter, network = 'default', filterPattern = null) {
    const body = {
      snapshot_before: snapshotBefore,
      snapshot_after: snapshotAfter,
      network
    };

    if (filterPattern) {
      body.filter_pattern = filterPattern;
    }

    return await apiClient.post('/verification/acl-diff', body);
  },

  /**
   * Validate configuration files.
   *
   * @param {string} snapshot - Snapshot name
   * @param {string} network - Network name (default: "default")
   * @param {Array<string>|null} validationTypes - Validation types (PARSE, UNDEFINED_REF, UNUSED, LOGIC)
   * @returns {Promise<Object>} Config validation result
   */
  async validateConfig(snapshot, network = 'default', validationTypes = null) {
    const body = {
      snapshot,
      network
    };

    if (validationTypes && validationTypes.length > 0) {
      body.validation_types = validationTypes;
    }

    return await apiClient.post('/verification/config-validation', body);
  },

  /**
   * Export verification result.
   *
   * @param {string} snapshot - Snapshot name
   * @param {string} resultId - Query result ID
   * @param {string} format - Export format (csv or json)
   * @returns {Promise<Blob>} Exported file
   */
  async exportResult(snapshot, resultId, format = 'json') {
    const response = await apiClient.get(
      `/snapshots/${snapshot}/verification/export?result_id=${resultId}&format=${format}`,
      { responseType: 'blob' }
    );
    return response;
  }
};

export default verificationService;
