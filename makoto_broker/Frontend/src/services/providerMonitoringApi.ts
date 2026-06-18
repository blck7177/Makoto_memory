/**
 * Provider Monitoring API Service
 * Handles all provider monitoring endpoints with HMAC authentication
 */

import { useAdminAuthStore } from '../stores/adminAuthStore';
import type {
  ProviderDashboardResponse,
  ProviderDetailedStatusResponse,
  HealthOverviewResponse,
  ContainerPerformance,
  TimeSeriesMetricsResponse,
  TimeSeriesMetricsParams,
  RealtimeStatsResponse,
  ResourceSummaryResponse,
} from '../types/providerMonitoring';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8080';

class ProviderMonitoringApi {
  /**
   * Helper method to make authenticated requests
   */
  private async makeRequest<T>(
    method: string,
    path: string,
    body?: any,
    queryParams?: URLSearchParams
  ): Promise<T> {
    const adminStore = useAdminAuthStore.getState();

    if (!adminStore.isAuthenticated) {
      throw new Error('Not authenticated. Please login first.');
    }

    // Build full URL with query params
    const fullPath = queryParams ? `${path}?${queryParams.toString()}` : path;
    const url = `${API_BASE_URL}${fullPath}`;

    // Get auth headers (path without query params for signature)
    const authHeaders = adminStore.getAuthHeaders(method, path, body);

    const response = await fetch(url, {
      method,
      headers: {
        ...authHeaders,
        'Content-Type': 'application/json',
      },
      body: body ? JSON.stringify(body) : undefined,
    });

    if (!response.ok) {
      let errorMessage = `Request failed: ${response.status}`;
      try {
        const errorData = await response.json();
        errorMessage = errorData.detail || errorMessage;
      } catch {
        // If response is not JSON, use status text
        errorMessage = `Request failed: ${response.statusText}`;
      }
      throw new Error(errorMessage);
    }

    return response.json();
  }

  /**
   * Get provider dashboard overview
   * Returns comprehensive dashboard data for all providers
   */
  async getProviderDashboard(): Promise<ProviderDashboardResponse> {
    return this.makeRequest<ProviderDashboardResponse>(
      'GET',
      '/admin/providers/dashboard'
    );
  }

  /**
   * Get detailed status for a specific provider
   * @param providerId - The provider ID to get details for
   */
  async getProviderDetailedStatus(
    providerId: string
  ): Promise<ProviderDetailedStatusResponse> {
    return this.makeRequest<ProviderDetailedStatusResponse>(
      'GET',
      `/admin/providers/${providerId}/detailed-status`
    );
  }

  /**
   * Get system-wide health overview
   */
  async getHealthOverview(): Promise<HealthOverviewResponse> {
    return this.makeRequest<HealthOverviewResponse>(
      'GET',
      '/admin/providers/health-overview'
    );
  }

  /**
   * Get performance data for all containers
   */
  async getAllContainersPerformance(): Promise<ContainerPerformance[]> {
    return this.makeRequest<ContainerPerformance[]>(
      'GET',
      '/admin/providers/containers/all'
    );
  }

  /**
   * Get time-series metrics for a provider
   * @param params - Query parameters for time-series data
   */
  async getTimeSeriesMetrics(
    params: TimeSeriesMetricsParams
  ): Promise<TimeSeriesMetricsResponse> {
    const queryParams = new URLSearchParams();
    queryParams.append('provider_id', params.provider_id);
    queryParams.append('metric_name', params.metric_name);

    if (params.time_range) {
      queryParams.append('time_range', params.time_range);
    }
    if (params.interval) {
      queryParams.append('interval', params.interval);
    }

    return this.makeRequest<TimeSeriesMetricsResponse>(
      'GET',
      '/admin/providers/metrics/timeseries',
      undefined,
      queryParams
    );
  }

  /**
   * Get real-time statistics
   */
  async getRealtimeStats(): Promise<RealtimeStatsResponse> {
    return this.makeRequest<RealtimeStatsResponse>(
      'GET',
      '/admin/providers/realtime/stats'
    );
  }

  /**
   * Get resource utilization summary
   */
  async getResourceSummary(): Promise<ResourceSummaryResponse> {
    return this.makeRequest<ResourceSummaryResponse>(
      'GET',
      '/admin/providers/resources/summary'
    );
  }

  /**
   * Test connection to provider monitoring endpoints
   */
  async testConnection(): Promise<{ status: string; message: string }> {
    try {
      const dashboard = await this.getProviderDashboard();
      return {
        status: 'success',
        message: `Connected successfully. Found ${dashboard.summary.total_providers} providers.`,
      };
    } catch (error) {
      return {
        status: 'error',
        message: error instanceof Error ? error.message : 'Unknown error occurred',
      };
    }
  }

  /**
   * Get provider status color based on status
   */
  getStatusColor(status: string): string {
    switch (status) {
      case 'active':
        return 'green';
      case 'inactive':
        return 'yellow';
      case 'offline':
        return 'red';
      case 'unhealthy':
        return 'orange';
      default:
        return 'gray';
    }
  }

  /**
   * Get health score color
   */
  getHealthScoreColor(score: number): string {
    if (score >= 80) return 'green';
    if (score >= 60) return 'yellow';
    if (score >= 40) return 'orange';
    return 'red';
  }

  /**
   * Format bytes to human readable string
   */
  formatBytes(bytes: number): string {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
  }

  /**
   * Format uptime seconds to human readable string
   */
  formatUptime(seconds: number): string {
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);

    const parts = [];
    if (days > 0) parts.push(`${days}d`);
    if (hours > 0) parts.push(`${hours}h`);
    if (minutes > 0) parts.push(`${minutes}m`);

    return parts.length > 0 ? parts.join(' ') : '< 1m';
  }

  /**
   * Calculate average from array of numbers
   */
  calculateAverage(numbers: number[]): number {
    if (numbers.length === 0) return 0;
    return numbers.reduce((a, b) => a + b, 0) / numbers.length;
  }
}

// Export singleton instance
export const providerMonitoringApi = new ProviderMonitoringApi();