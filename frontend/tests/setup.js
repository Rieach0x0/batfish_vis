/**
 * Jest test setup file
 *
 * Mocks import.meta for ESM modules in test environment
 */

// Mock import.meta.env for Vite
Object.defineProperty(globalThis, 'import', {
  value: {
    meta: {
      env: {
        VITE_API_URL: 'http://localhost:8000/api'
      }
    }
  },
  writable: true,
  configurable: true
});
