/**
 * Clinical API Client
 * 危重症早期预警与处置平台 - 临床 API 客户端
 *
 * Version: 1.0.0
 *
 * This module provides a unified API client for clinical applications.
 * It handles authentication, error handling, request deduplication,
 * and mutation protection.
 *
 * Guidelines:
 * - All requests use relative paths /api/v1/*
 * - Credentials: same-origin
 * - Accept: application/json
 * - Unified error handling for 401, 403, 404, 409, 422, 429, 500, 503
 * - AbortController support
 * - GET request deduplication
 * - POST mutation protection (no double submit)
 * - No sensitive data logging
 * - Resource ID validation before URL construction
 */

(function() {
  'use strict';

  // ============================================================================
  // Constants
  // ============================================================================

  const API_BASE = '/api/v1';
  const DEFAULT_HEADERS = {
    'Accept': 'application/json',
  };
  const JSON_HEADERS = {
    'Content-Type': 'application/json',
  };

  // ============================================================================
  // Resource ID Validation
  // ============================================================================

  /**
   * Validate that a value is a valid resource ID
   * Prevents null/undefined/empty string from being used in API calls
   *
   * @param {*} value - The value to validate
   * @returns {boolean} - True if valid resource ID
   */
  function isValidResourceId(value) {
    if (value === null || value === undefined) return false;
    if (typeof value !== 'string') return false;
    const trimmed = value.trim();
    if (trimmed === '') return false;
    if (trimmed === 'null') return false;
    if (trimmed === 'undefined') return false;
    // Check for control characters
    if (/[\x00-\x1f\x7f]/.test(trimmed)) return false;
    return true;
  }

  /**
   * Safely encode a resource ID for use in URL paths
   * Returns null if the ID is not valid
   *
   * @param {string} value - The resource ID to encode
   * @returns {string|null} - Encoded ID or null if invalid
   */
  function encodeResourceId(value) {
    if (!isValidResourceId(value)) return null;
    return encodeURIComponent(value.trim());
  }

  // ============================================================================
  // Error Classes
  // ============================================================================

  /**
   * Base API Error class
   */
  class ApiError extends Error {
    constructor(message, status, detail = null) {
      super(message);
      this.name = 'ApiError';
      this.status = status;
      this.detail = detail;
    }
  }

  /**
   * Authentication Error (401)
   */
  class AuthenticationError extends ApiError {
    constructor(message = '未登录或登录已过期', detail = null) {
      super(message, 401, detail);
      this.name = 'AuthenticationError';
    }
  }

  /**
   * Authorization Error (403)
   */
  class ForbiddenError extends ApiError {
    constructor(message = '无权限执行此操作', detail = null) {
      super(message, 403, detail);
      this.name = 'ForbiddenError';
    }
  }

  /**
   * Not Found Error (404)
   */
  class NotFoundError extends ApiError {
    constructor(message = '请求的资源不存在', detail = null) {
      super(message, 404, detail);
      this.name = 'NotFoundError';
    }
  }

  /**
   * Conflict Error (409)
   */
  class ConflictError extends ApiError {
    constructor(message = '数据冲突，请刷新后重试', detail = null) {
      super(message, 409, detail);
      this.name = 'ConflictError';
    }
  }

  /**
   * Validation Error (422)
   */
  class ValidationError extends ApiError {
    constructor(message = '输入数据验证失败', detail = null) {
      super(message, 422, detail);
      this.name = 'ValidationError';
    }
  }

  /**
   * Rate Limit Error (429)
   */
  class RateLimitError extends ApiError {
    constructor(message = '请求过于频繁，请稍后重试', detail = null) {
      super(message, 429, detail);
      this.name = 'RateLimitError';
    }
  }

  /**
   * Server Error (500/503)
   */
  class ServerError extends ApiError {
    constructor(message = '服务器异常，请稍后重试', status = 500, detail = null) {
      super(message, status, detail);
      this.name = 'ServerError';
    }
  }

  // ============================================================================
  // Request Deduplication
  // ============================================================================

  /**
   * Map to track in-flight GET requests for deduplication
   * Key: request URL
   * Value: Promise resolving to response
   */
  const pendingRequests = new Map();

  /**
   * Generate a deduplication key for a GET request
   *
   * @param {string} url - The request URL
   * @param {Object} options - Request options
   * @returns {string} - Deduplication key
   */
  function getDeduplicationKey(url, options) {
    // Only deduplicate GET requests
    if (options && options.method && options.method.toUpperCase() !== 'GET') {
      return null;
    }
    return url;
  }

  // ============================================================================
  // Mutation Protection
  // ============================================================================

  /**
   * Map to track in-flight mutation requests
   * Key: request URL + method
   * Value: Promise resolving to response
   */
  const pendingMutations = new Map();

  /**
   * Generate a mutation protection key
   *
   * @param {string} url - The request URL
   * @param {Object} options - Request options
   * @returns {string} - Mutation key
   */
  function getMutationKey(url, options) {
    const method = (options && options.method) ? options.method.toUpperCase() : 'GET';
    // Only protect mutation requests (POST, PUT, PATCH, DELETE)
    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
      return `${method}:${url}`;
    }
    return null;
  }

  // ============================================================================
  // Core API Request Function
  // ============================================================================

  /**
   * Make an API request with unified error handling
   *
   * @param {string} path - API path (relative to /api/v1)
   * @param {Object} options - Request options
   * @param {string} options.method - HTTP method (default: GET)
   * @param {Object} options.body - Request body (will be JSON stringified)
   * @param {Object} options.headers - Additional headers
   * @param {AbortSignal} options.signal - Abort signal for cancellation
   * @param {boolean} options.skipDedup - Skip request deduplication
   * @param {boolean} options.skipMutationCheck - Skip mutation protection
   * @param {number} options.maxRetries - Max retries for GET requests (default: 2)
   * @returns {Promise<any>} - Parsed JSON response
   */
  async function apiRequest(path, options = {}) {
    // Validate path
    if (!path || typeof path !== 'string') {
      throw new Error('Invalid API path');
    }

    // Construct full URL
    const url = path.startsWith('http') ? path : `${API_BASE}${path}`;

    // Setup default options
    const method = (options.method || 'GET').toUpperCase();
    const headers = { ...DEFAULT_HEADERS, ...options.headers };

    // Add Content-Type for JSON bodies
    if (options.body && typeof options.body === 'object') {
      Object.assign(headers, JSON_HEADERS);
    }

    // Check for deduplication (GET requests)
    const dedupKey = getDeduplicationKey(url, options);
    if (dedupKey && !options.skipDedup && pendingRequests.has(dedupKey)) {
      return pendingRequests.get(dedupKey);
    }

    // Check for mutation protection
    const mutationKey = getMutationKey(url, options);
    if (mutationKey && !options.skipMutationCheck && pendingMutations.has(mutationKey)) {
      throw new Error('请勿重复提交');
    }

    // Track the request
    const requestPromise = executeRequest(url, {
      method,
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
      credentials: 'same-origin',
    }, options.maxRetries);

    // Store in appropriate map
    if (dedupKey && !options.skipDedup) {
      pendingRequests.set(dedupKey, requestPromise);
      requestPromise.finally(() => pendingRequests.delete(dedupKey));
    }
    if (mutationKey && !options.skipMutationCheck) {
      pendingMutations.set(mutationKey, requestPromise);
      requestPromise.finally(() => pendingMutations.delete(mutationKey));
    }

    return requestPromise;
  }

  /**
   * Execute the actual fetch request with retry logic for GET requests
   *
   * @param {string} url - Full request URL
   * @param {RequestInit} fetchOptions - Fetch options
   * @param {number} maxRetries - Max retries for GET requests
   * @returns {Promise<any>} - Parsed JSON response
   */
  async function executeRequest(url, fetchOptions, maxRetries = 2) {
    let lastError;
    const isGetRequest = fetchOptions.method === 'GET';
    const maxAttempts = isGetRequest ? maxRetries + 1 : 1;

    for (let attempt = 1; attempt <= maxAttempts; attempt++) {
      try {
        const response = await fetch(url, fetchOptions);

        // Handle non-JSON responses
        const contentType = response.headers.get('content-type');
        const isJson = contentType && contentType.includes('application/json');

        if (!response.ok) {
          let errorDetail = null;
          let errorMessage = '请求失败';

          if (isJson) {
            try {
              const errorData = await response.json();
              errorDetail = errorData.detail || errorData.error;
              errorMessage = errorData.detail || errorData.error || errorMessage;
            } catch (e) {
              // JSON parse error, use default message
            }
          }

          // Map status to specific error classes
          switch (response.status) {
            case 401:
              throw new AuthenticationError(errorMessage, errorDetail);
            case 403:
              throw new ForbiddenError(errorMessage, errorDetail);
            case 404:
              throw new NotFoundError(errorMessage, errorDetail);
            case 409:
              throw new ConflictError(errorMessage, errorDetail);
            case 422:
              throw new ValidationError(errorMessage, errorDetail);
            case 429:
              throw new RateLimitError(errorMessage, errorDetail);
            case 500:
            case 503:
              throw new ServerError(errorMessage, response.status, errorDetail);
            default:
              throw new ApiError(errorMessage, response.status, errorDetail);
          }
        }

        // Handle successful responses
        if (response.status === 204) {
          return null;
        }

        if (isJson) {
          return await response.json();
        }

        // Non-JSON success response
        throw new ApiError('响应格式错误', response.status);

      } catch (error) {
        lastError = error;

        // Don't retry on client errors or abort
        if (error instanceof ApiError || error.name === 'AbortError') {
          throw error;
        }

        // Don't retry if this is the last attempt
        if (attempt === maxAttempts) {
          throw error;
        }

        // Exponential backoff for GET retries
        if (isGetRequest) {
          const delay = Math.min(1000 * Math.pow(2, attempt - 1), 5000);
          await new Promise(resolve => setTimeout(resolve, delay));
        }
      }
    }

    throw lastError;
  }

  // ============================================================================
  // Session API
  // ============================================================================

  /**
   * Get current session information
   *
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Session data
   */
  async function getCurrentSession(signal) {
    return apiRequest('/session/current', { signal, skipDedup: false });
  }

  // ============================================================================
  // Patient API
  // ============================================================================

  /**
   * List patients with optional filters
   *
   * @param {Object} filters - Query filters
   * @param {string} filters.organization_id - Organization ID
   * @param {string} filters.facility_id - Facility ID
   * @param {string} filters.status - Patient status
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Patient list
   */
  async function listPatients(filters = {}, signal) {
    const params = new URLSearchParams();
    if (filters.organization_id) params.append('organization_id', filters.organization_id);
    if (filters.facility_id) params.append('facility_id', filters.facility_id);
    if (filters.status) params.append('status', filters.status);

    const queryString = params.toString();
    const path = `/patients${queryString ? '?' + queryString : ''}`;

    return apiRequest(path, { signal });
  }

  /**
   * Get a specific patient
   *
   * @param {string} patientId - Patient ID
   * @param {Object} options - Additional options
   * @param {string} options.organization_id - Organization ID
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Patient data
   */
  async function getPatient(patientId, options = {}, signal) {
    const encodedId = encodeResourceId(patientId);
    if (!encodedId) {
      throw new Error('无效的患者 ID');
    }

    const params = new URLSearchParams();
    if (options.organization_id) params.append('organization_id', options.organization_id);

    const queryString = params.toString();
    const path = `/patients/${encodedId}${queryString ? '?' + queryString : ''}`;

    return apiRequest(path, { signal });
  }

  /**
   * Create a demo patient (Demo/authorized scenarios only)
   *
   * @param {Object} payload - Patient data
   * @param {string} payload.organization_id - Organization ID
   * @param {string} payload.facility_id - Facility ID
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Created patient
   */
  async function createDemoPatient(payload, signal) {
    return apiRequest('/patients', {
      method: 'POST',
      body: payload,
      signal,
      skipDedup: true,
      skipMutationCheck: false,
    });
  }

  // ============================================================================
  // Encounter API
  // ============================================================================

  /**
   * List encounters for a patient
   *
   * @param {string} patientId - Patient ID
   * @param {Object} filters - Query filters
   * @param {string} filters.organization_id - Organization ID
   * @param {string} filters.status - Encounter status
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Encounter list
   */
  async function listEncounters(patientId, filters = {}, signal) {
    const encodedId = encodeResourceId(patientId);
    if (!encodedId) {
      throw new Error('无效的患者 ID');
    }

    const params = new URLSearchParams();
    if (filters.organization_id) params.append('organization_id', filters.organization_id);
    if (filters.status) params.append('status', filters.status);

    const queryString = params.toString();
    const path = `/patients/${encodedId}/encounters${queryString ? '?' + queryString : ''}`;

    return apiRequest(path, { signal });
  }

  /**
   * Get a specific encounter
   *
   * @param {string} encounterId - Encounter ID
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Encounter data
   */
  async function getEncounter(encounterId, signal) {
    const encodedId = encodeResourceId(encounterId);
    if (!encodedId) {
      throw new Error('无效的住院记录 ID');
    }

    return apiRequest(`/encounters/${encodedId}`, { signal });
  }

  /**
   * Create a demo encounter (Demo/authorized scenarios only)
   *
   * @param {string} patientId - Patient ID
   * @param {Object} payload - Encounter data
   * @param {string} payload.organization_id - Organization ID
   * @param {string} payload.facility_id - Facility ID
   * @param {string} payload.care_unit_code - Care unit code
   * @param {string} payload.admitted_at - Admission time (ISO string)
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Created encounter
   */
  async function createDemoEncounter(patientId, payload, signal) {
    const encodedId = encodeResourceId(patientId);
    if (!encodedId) {
      throw new Error('无效的患者 ID');
    }

    return apiRequest(`/patients/${encodedId}/encounters`, {
      method: 'POST',
      body: payload,
      signal,
      skipDedup: true,
      skipMutationCheck: false,
    });
  }

  // ============================================================================
  // Clinical Data API
  // ============================================================================

  /**
   * Get latest clinical data for an encounter
   *
   * @param {string} encounterId - Encounter ID
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Clinical data
   */
  async function getLatestClinicalData(encounterId, signal) {
    const encodedId = encodeResourceId(encounterId);
    if (!encodedId) {
      throw new Error('无效的住院记录 ID');
    }

    return apiRequest(`/encounters/${encodedId}/clinical-data/latest`, { signal });
  }

  /**
   * List clinical data for an encounter
   *
   * @param {string} encounterId - Encounter ID
   * @param {Object} filters - Query filters
   * @param {string} filters.organization_id - Organization ID
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Clinical data list
   */
  async function listClinicalData(encounterId, filters = {}, signal) {
    const encodedId = encodeResourceId(encounterId);
    if (!encodedId) {
      throw new Error('无效的住院记录 ID');
    }

    const params = new URLSearchParams();
    if (filters.organization_id) params.append('organization_id', filters.organization_id);

    const queryString = params.toString();
    const path = `/encounters/${encodedId}/clinical-data${queryString ? '?' + queryString : ''}`;

    return apiRequest(path, { signal });
  }

  // ============================================================================
  // Evaluation API
  // ============================================================================

  /**
   * Evaluate an encounter (run risk assessment)
   *
   * @param {string} encounterId - Encounter ID
   * @param {Object} payload - Evaluation parameters
   * @param {string} payload.organization_id - Organization ID
   * @param {string} payload.evaluation_time - Evaluation time (ISO string)
   * @param {string} payload.score_variant - Score variant
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Evaluation result
   */
  async function evaluateEncounter(encounterId, payload, signal) {
    const encodedId = encodeResourceId(encounterId);
    if (!encodedId) {
      throw new Error('无效的住院记录 ID');
    }

    return apiRequest(`/encounters/${encodedId}/evaluate`, {
      method: 'POST',
      body: payload,
      signal,
      skipDedup: true,
      skipMutationCheck: false,
    });
  }

  // ============================================================================
  // Trends API
  // ============================================================================

  /**
   * Get trend data for an encounter
   *
   * @param {string} encounterId - Encounter ID
   * @param {Object} filters - Query filters
   * @param {string} filters.organization_id - Organization ID
   * @param {string} filters.codes - Comma-separated clinical codes
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Trend data
   */
  async function getTrends(encounterId, filters = {}, signal) {
    const encodedId = encodeResourceId(encounterId);
    if (!encodedId) {
      throw new Error('无效的住院记录 ID');
    }

    const params = new URLSearchParams();
    if (filters.organization_id) params.append('organization_id', filters.organization_id);
    if (filters.codes) params.append('codes', filters.codes);

    const queryString = params.toString();
    const path = `/encounters/${encodedId}/trends${queryString ? '?' + queryString : ''}`;

    return apiRequest(path, { signal });
  }

  // ============================================================================
  // Import API
  // ============================================================================

  /**
   * Preview import data
   *
   * @param {string} encounterId - Encounter ID
   * @param {File} file - File to import
   * @param {Object} options - Additional options
   * @param {string} options.organization_id - Organization ID
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Preview result
   */
  async function previewImport(encounterId, file, options = {}, signal) {
    const encodedId = encodeResourceId(encounterId);
    if (!encodedId) {
      throw new Error('无效的住院记录 ID');
    }

    const formData = new FormData();
    formData.append('file', file);

    const params = new URLSearchParams();
    params.append('encounter_id', encodedId);
    if (options.organization_id) params.append('organization_id', options.organization_id);

    const url = `${API_BASE}/imports/clinical-data/preview?${params.toString()}`;

    const response = await fetch(url, {
      method: 'POST',
      body: formData,
      credentials: 'same-origin',
      signal,
    });

    if (!response.ok) {
      let errorDetail = null;
      let errorMessage = '预览失败';

      try {
        const errorData = await response.json();
        errorDetail = errorData.detail || errorData.error;
        errorMessage = errorData.detail || errorData.error || errorMessage;
      } catch (e) {
        // JSON parse error
      }

      throw new ApiError(errorMessage, response.status, errorDetail);
    }

    return response.json();
  }

  /**
   * Confirm import
   *
   * @param {string} importId - Import ID
   * @param {Object} payload - Confirmation data
   * @param {string} payload.organization_id - Organization ID
   * @param {AbortSignal} signal - Abort signal
   * @returns {Promise<Object>} - Confirmation result
   */
  async function confirmImport(importId, payload, signal) {
    const encodedId = encodeResourceId(importId);
    if (!encodedId) {
      throw new Error('无效的导入 ID');
    }

    return apiRequest(`/imports/clinical-data/${encodedId}/confirm`, {
      method: 'POST',
      body: payload,
      signal,
      skipDedup: true,
      skipMutationCheck: false,
    });
  }

  // ============================================================================
  // Public API
  // ============================================================================

  // Export public API
  window.ClinicalAPI = {
    // Utility
    isValidResourceId,
    encodeResourceId,

    // Error classes
    ApiError,
    AuthenticationError,
    ForbiddenError,
    NotFoundError,
    ConflictError,
    ValidationError,
    RateLimitError,
    ServerError,

    // Core
    apiRequest,

    // Session
    getCurrentSession,

    // Patients
    listPatients,
    getPatient,
    createDemoPatient,

    // Encounters
    listEncounters,
    getEncounter,
    createDemoEncounter,

    // Clinical Data
    getLatestClinicalData,
    listClinicalData,

    // Evaluation
    evaluateEncounter,

    // Trends
    getTrends,

    // Import
    previewImport,
    confirmImport,
  };

})();
