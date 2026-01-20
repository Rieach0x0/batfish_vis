/**
 * Unit tests for VerificationPanel component
 *
 * Tests form value extraction, query execution, and result rendering
 */

import { describe, it, expect, beforeEach, afterEach, jest } from '@jest/globals';
import { createVerificationPanel } from '../../src/components/VerificationPanel.js';

describe('VerificationPanel', () => {
  let container;
  let panel;
  const mockSnapshot = 'test-snapshot';
  const mockNetwork = 'default';

  beforeEach(() => {
    // Setup DOM
    container = document.createElement('div');
    document.body.appendChild(container);

    // Mock fetch globally
    global.fetch = jest.fn();

    // Create panel
    panel = createVerificationPanel(container, mockSnapshot, mockNetwork);
  });

  afterEach(() => {
    // Cleanup
    if (panel && panel.destroy) {
      panel.destroy();
    }
    document.body.removeChild(container);
    jest.restoreAllMocks();
  });

  describe('Initial Rendering', () => {
    it('should render verification panel with default reachability form', () => {
      expect(container.querySelector('.verification-panel')).toBeTruthy();
      expect(container.querySelector('.verification-header h3').textContent).toBe('Configuration Verification');

      // Should show reachability form by default
      expect(container.querySelector('#srcIp')).toBeTruthy();
      expect(container.querySelector('#dstIp')).toBeTruthy();
      expect(container.querySelector('#srcNode')).toBeTruthy();
    });

    it('should render empty results state initially', () => {
      const emptyState = container.querySelector('.empty-state');
      expect(emptyState).toBeTruthy();
      expect(emptyState.textContent).toContain('No queries executed yet');
    });

    it('should have all three query type buttons', () => {
      const buttons = container.querySelectorAll('.query-type-btn');
      expect(buttons.length).toBe(3);
      expect(buttons[0].dataset.type).toBe('reachability');
      expect(buttons[1].dataset.type).toBe('acl');
      expect(buttons[2].dataset.type).toBe('routing');
    });
  });

  describe('Form Switching', () => {
    it('should switch to ACL form when ACL button is clicked', () => {
      const aclBtn = container.querySelector('[data-type="acl"]');
      aclBtn.click();

      expect(container.querySelector('#filterName')).toBeTruthy();
      expect(container.querySelector('#srcIp')).toBeTruthy();
      expect(container.querySelector('#dstIp')).toBeTruthy();
      expect(container.querySelector('#protocol')).toBeTruthy();
    });

    it('should switch to routing form when routing button is clicked', () => {
      const routingBtn = container.querySelector('[data-type="routing"]');
      routingBtn.click();

      expect(container.querySelector('#nodes')).toBeTruthy();
      expect(container.querySelector('#networkFilter')).toBeTruthy();
    });

    it('should switch back to reachability form', () => {
      // Switch to ACL
      container.querySelector('[data-type="acl"]').click();
      expect(container.querySelector('#filterName')).toBeTruthy();

      // Switch back to reachability
      container.querySelector('[data-type="reachability"]').click();
      expect(container.querySelector('#srcIp')).toBeTruthy();
      expect(container.querySelector('#dstIp')).toBeTruthy();
      expect(container.querySelector('#srcNode')).toBeTruthy();
      expect(container.querySelector('#filterName')).toBeFalsy();
    });
  });

  describe('Reachability Query - CRITICAL BUG FIX TEST', () => {
    it('should extract form values BEFORE render destroys the form', async () => {
      // Fill in form
      const srcIpInput = container.querySelector('#srcIp');
      const dstIpInput = container.querySelector('#dstIp');
      const srcNodeInput = container.querySelector('#srcNode');

      srcIpInput.value = '192.168.1.10';
      dstIpInput.value = '10.0.0.5';
      srcNodeInput.value = 'router-01';

      // Mock successful API response
      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          query_id: 'q_123',
          query_type: 'reachability',
          status: 'SUCCESS',
          execution_time_ms: 150,
          flow_traces: [
            {
              disposition: 'ACCEPTED',
              hops: [
                { node: 'router-01', action: 'FORWARD', interface_in: 'eth0', interface_out: 'eth1' }
              ]
            }
          ]
        })
      });

      // Execute query
      const executeBtn = container.querySelector('#executeQuery');
      await executeBtn.click();

      // Wait for async execution
      await new Promise(resolve => setTimeout(resolve, 100));

      // Verify fetch was called with correct parameters
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/verification/reachability',
        expect.objectContaining({
          method: 'POST',
          headers: expect.objectContaining({
            'Content-Type': 'application/json'
          }),
          body: JSON.stringify({
            snapshot: mockSnapshot,
            network: mockNetwork,
            src_ip: '192.168.1.10',
            dst_ip: '10.0.0.5',
            src_node: 'router-01'
          })
        })
      );
    });

    it('should show error when srcIp is missing', async () => {
      // Fill only dstIp
      const dstIpInput = container.querySelector('#dstIp');
      dstIpInput.value = '10.0.0.5';

      // Mock window.alert
      const alertMock = jest.spyOn(window, 'alert').mockImplementation(() => {});

      // Execute query
      const executeBtn = container.querySelector('#executeQuery');
      await executeBtn.click();

      // Wait for async execution
      await new Promise(resolve => setTimeout(resolve, 100));

      // Should show error alert
      expect(alertMock).toHaveBeenCalledWith('Query failed: Source IP and Destination IP are required');

      alertMock.mockRestore();
    });

    it('should show error when dstIp is missing', async () => {
      // Fill only srcIp
      const srcIpInput = container.querySelector('#srcIp');
      srcIpInput.value = '192.168.1.10';

      // Mock window.alert
      const alertMock = jest.spyOn(window, 'alert').mockImplementation(() => {});

      // Execute query
      const executeBtn = container.querySelector('#executeQuery');
      await executeBtn.click();

      // Wait for async execution
      await new Promise(resolve => setTimeout(resolve, 100));

      // Should show error alert
      expect(alertMock).toHaveBeenCalledWith('Query failed: Source IP and Destination IP are required');

      alertMock.mockRestore();
    });

    it('should work without srcNode (optional parameter)', async () => {
      // Fill only required fields
      const srcIpInput = container.querySelector('#srcIp');
      const dstIpInput = container.querySelector('#dstIp');

      srcIpInput.value = '192.168.1.10';
      dstIpInput.value = '10.0.0.5';

      // Mock successful API response
      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          query_id: 'q_124',
          query_type: 'reachability',
          status: 'SUCCESS',
          execution_time_ms: 120,
          flow_traces: []
        })
      });

      // Execute query
      const executeBtn = container.querySelector('#executeQuery');
      await executeBtn.click();

      // Wait for async execution
      await new Promise(resolve => setTimeout(resolve, 100));

      // Should NOT include src_node in request body
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/verification/reachability',
        expect.objectContaining({
          body: JSON.stringify({
            snapshot: mockSnapshot,
            network: mockNetwork,
            src_ip: '192.168.1.10',
            dst_ip: '10.0.0.5'
          })
        })
      );
    });
  });

  describe('ACL Query', () => {
    beforeEach(() => {
      // Switch to ACL form
      container.querySelector('[data-type="acl"]').click();
    });

    it('should extract ACL form values correctly', async () => {
      // Fill in form
      container.querySelector('#filterName').value = 'ACL_WAN';
      container.querySelector('#srcIp').value = '192.168.1.10';
      container.querySelector('#dstIp').value = '10.0.0.5';
      container.querySelector('#protocol').value = 'TCP';

      // Mock successful API response
      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          query_id: 'q_125',
          query_type: 'acl',
          status: 'SUCCESS',
          execution_time_ms: 80,
          acl_results: []
        })
      });

      // Execute query
      await container.querySelector('#executeQuery').click();
      await new Promise(resolve => setTimeout(resolve, 100));

      // Verify fetch was called with correct parameters
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/verification/acl',
        expect.objectContaining({
          body: JSON.stringify({
            snapshot: mockSnapshot,
            network: mockNetwork,
            filter_name: 'ACL_WAN',
            src_ip: '192.168.1.10',
            dst_ip: '10.0.0.5',
            protocol: 'TCP'
          })
        })
      );
    });

    it('should show error when filterName is missing', async () => {
      // Fill only IP addresses
      container.querySelector('#srcIp').value = '192.168.1.10';
      container.querySelector('#dstIp').value = '10.0.0.5';

      const alertMock = jest.spyOn(window, 'alert').mockImplementation(() => {});

      await container.querySelector('#executeQuery').click();
      await new Promise(resolve => setTimeout(resolve, 100));

      expect(alertMock).toHaveBeenCalledWith('Query failed: Filter name, Source IP, and Destination IP are required');

      alertMock.mockRestore();
    });
  });

  describe('Routing Query', () => {
    beforeEach(() => {
      // Switch to routing form
      container.querySelector('[data-type="routing"]').click();
    });

    it('should extract routing form values correctly', async () => {
      // Fill in form
      container.querySelector('#nodes').value = 'router-01, router-02';
      container.querySelector('#networkFilter').value = '10.0.0.0/8';

      // Mock successful API response
      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          query_id: 'q_126',
          query_type: 'routing',
          status: 'SUCCESS',
          execution_time_ms: 200,
          route_entries: []
        })
      });

      // Execute query
      await container.querySelector('#executeQuery').click();
      await new Promise(resolve => setTimeout(resolve, 100));

      // Verify fetch was called with correct parameters
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/verification/routing',
        expect.objectContaining({
          body: JSON.stringify({
            snapshot: mockSnapshot,
            network: mockNetwork,
            nodes: ['router-01', 'router-02'],
            network_filter: '10.0.0.0/8'
          })
        })
      );
    });

    it('should work without nodes and networkFilter (both optional)', async () => {
      // Leave form empty

      // Mock successful API response
      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          query_id: 'q_127',
          query_type: 'routing',
          status: 'SUCCESS',
          execution_time_ms: 180,
          route_entries: []
        })
      });

      // Execute query
      await container.querySelector('#executeQuery').click();
      await new Promise(resolve => setTimeout(resolve, 100));

      // Should send request without nodes and network_filter
      expect(global.fetch).toHaveBeenCalledWith(
        '/api/verification/routing',
        expect.objectContaining({
          body: JSON.stringify({
            snapshot: mockSnapshot,
            network: mockNetwork
          })
        })
      );
    });
  });

  describe('Query Results Rendering', () => {
    it('should display reachability results', async () => {
      // Fill and execute reachability query
      container.querySelector('#srcIp').value = '192.168.1.10';
      container.querySelector('#dstIp').value = '10.0.0.5';

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          query_id: 'q_128',
          query_type: 'reachability',
          status: 'SUCCESS',
          execution_time_ms: 150,
          flow_traces: [
            {
              disposition: 'ACCEPTED',
              hops: [
                { node: 'router-01', action: 'FORWARD', interface_in: 'eth0', interface_out: 'eth1' },
                { node: 'router-02', action: 'ACCEPT', interface_in: 'eth0', interface_out: null }
              ]
            }
          ]
        })
      });

      await container.querySelector('#executeQuery').click();
      await new Promise(resolve => setTimeout(resolve, 100));

      // Check results are displayed
      const resultContainer = container.querySelector('.verification-result');
      expect(resultContainer).toBeTruthy();
      expect(resultContainer.classList.contains('success')).toBe(true);
      expect(resultContainer.textContent).toContain('150ms');
      expect(resultContainer.textContent).toContain('ACCEPTED');
    });

    it('should display error results', async () => {
      // Fill and execute query that will fail
      container.querySelector('#srcIp').value = '192.168.1.10';
      container.querySelector('#dstIp').value = '10.0.0.5';

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          query_id: 'q_129',
          query_type: 'reachability',
          status: 'FAILED',
          execution_time_ms: 50,
          error_message: 'Snapshot not found'
        })
      });

      await container.querySelector('#executeQuery').click();
      await new Promise(resolve => setTimeout(resolve, 100));

      // Check error is displayed
      const errorResult = container.querySelector('.verification-result.error');
      expect(errorResult).toBeTruthy();
      expect(errorResult.textContent).toContain('Query Failed');
      expect(errorResult.textContent).toContain('Snapshot not found');
    });
  });

  describe('Query History', () => {
    it('should add query to history after execution', async () => {
      container.querySelector('#srcIp').value = '192.168.1.10';
      container.querySelector('#dstIp').value = '10.0.0.5';

      global.fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          query_id: 'q_130',
          query_type: 'reachability',
          status: 'SUCCESS',
          execution_time_ms: 100,
          flow_traces: []
        })
      });

      await container.querySelector('#executeQuery').click();
      await new Promise(resolve => setTimeout(resolve, 100));

      // Check history is displayed
      const historyContainer = container.querySelector('.query-history');
      expect(historyContainer).toBeTruthy();
      expect(historyContainer.textContent).toContain('Recent Queries');
      expect(historyContainer.textContent).toContain('Reachability');
      expect(historyContainer.textContent).toContain('SUCCESS');
    });
  });
});
