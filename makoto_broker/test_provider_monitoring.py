"""
Test script for provider monitoring dashboard endpoints
Tests all new admin endpoints with HMAC authentication
"""

import asyncio
import aiohttp
import hmac
import hashlib
import json
import os
from datetime import datetime
from typing import Dict, Any
import traceback

# Configuration
BASE_URL = "http://localhost:8080"  # Broker runs on port 8080
ADMIN_HMAC_KEY = os.getenv("ADMIN_HMAC_KEY", "")
ADMIN_USER = "JieYe"

# Color codes for output
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
RESET = '\033[0m'

# Set UTF-8 encoding for Windows console
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def generate_hmac_signature(secret: str, method: str, path: str, timestamp: str, body: Any = None) -> str:
    """Generate HMAC signature matching the broker's expected format"""
    # Create the message to sign
    if body:
        if isinstance(body, dict):
            # Sort keys and use compact JSON format
            body_str = json.dumps(body, separators=(',', ':'), sort_keys=True)
        else:
            body_str = str(body)
    else:
        body_str = ""

    # Format: METHOD|PATH|TIMESTAMP|BODY (pipe separator, uppercase method)
    message = f"{method.upper()}|{path}|{timestamp}|{body_str}"

    # Generate HMAC signature
    signature = hmac.new(
        secret.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()

    return signature

async def make_admin_request(
    session: aiohttp.ClientSession,
    method: str,
    path: str,
    params: Dict[str, Any] = None,
    json_data: Dict[str, Any] = None
) -> Dict[str, Any]:
    """Make an authenticated admin request"""

    # Generate timestamp (in seconds)
    import time
    timestamp = str(int(time.time()))

    # For signature, use path without query parameters
    path_for_signature = path.split('?')[0]

    # Generate HMAC signature
    signature = generate_hmac_signature(
        ADMIN_HMAC_KEY,
        method,
        path_for_signature,
        timestamp,
        json_data
    )

    # Prepare headers
    headers = {
        "X-Admin-ID": ADMIN_USER,
        "X-Admin-Timestamp": timestamp,
        "X-Admin-Signature": signature,
        "Content-Type": "application/json"
    }

    # Make request
    url = f"{BASE_URL}{path}"

    try:
        async with session.request(
            method,
            url,
            headers=headers,
            params=params,
            json=json_data
        ) as response:
            response_text = await response.text()

            if response.status == 200:
                return {
                    "success": True,
                    "data": json.loads(response_text) if response_text else None,
                    "status": response.status
                }
            else:
                return {
                    "success": False,
                    "error": response_text,
                    "status": response.status
                }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "status": 0
        }

async def test_providers_dashboard():
    """Test GET /admin/providers/dashboard"""
    print(f"\n{BLUE}Testing GET /admin/providers/dashboard{RESET}")

    async with aiohttp.ClientSession() as session:
        result = await make_admin_request(session, "GET", "/admin/providers/dashboard")

        if result["success"]:
            print(f"{GREEN}[OK] Dashboard endpoint successful{RESET}")
            data = result["data"]

            # Check response structure
            if "providers" in data and "summary" in data:
                print(f"  - Found {len(data['providers'])} providers")
                summary = data["summary"]
                print(f"  - System health: {summary.get('system_health', 'unknown')}")
                print(f"  - Active providers: {summary.get('active_providers', 0)}/{summary.get('total_providers', 0)}")
                print(f"  - Total containers: {summary.get('total_containers', 0)}")
                print(f"  - Active containers: {summary.get('active_containers', 0)}")

                # Display provider details
                for provider in data['providers'][:3]:  # Show first 3 providers
                    print(f"\n  Provider: {provider['provider_name']}")
                    print(f"    - ID: {provider['provider_id']}")
                    print(f"    - Status: {provider['status']}")
                    print(f"    - Health Score: {provider.get('health_score', 0):.1f}")
                    print(f"    - Containers: {provider.get('container_count', 0)}")
            else:
                print(f"{YELLOW}[WARN] Response missing expected fields{RESET}")
        else:
            print(f"{RED}[FAIL] Dashboard endpoint failed: {result['error']}{RESET}")

        return result["success"]

async def test_provider_detailed_status(provider_id: str = None):
    """Test GET /admin/providers/{provider_id}/detailed-status"""
    print(f"\n{BLUE}Testing GET /admin/providers/{{provider_id}}/detailed-status{RESET}")

    # If no provider_id provided, first get list of providers
    if not provider_id:
        async with aiohttp.ClientSession() as session:
            dashboard_result = await make_admin_request(session, "GET", "/admin/providers/dashboard")
            if dashboard_result["success"] and dashboard_result["data"]["providers"]:
                provider_id = dashboard_result["data"]["providers"][0]["provider_id"]
                print(f"  Using provider_id: {provider_id}")
            else:
                print(f"{YELLOW}[WARN] No providers found to test detailed status{RESET}")
                return False

    async with aiohttp.ClientSession() as session:
        result = await make_admin_request(session, "GET", f"/admin/providers/{provider_id}/detailed-status")

        if result["success"]:
            print(f"{GREEN}[OK] Detailed status endpoint successful{RESET}")
            data = result["data"]

            if "provider" in data:
                provider = data["provider"]
                print(f"  Provider: {provider['provider_name']}")
                print(f"  - Status: {provider['status']}")
                print(f"  - Containers: {len(provider.get('containers', []))}")
                print(f"  - Performance trend: {data.get('performance_trend', 'unknown')}")

                # Show container details
                for container in provider.get('containers', [])[:2]:
                    print(f"\n  Container: {container['container_id']}")
                    print(f"    - Type: {container['container_type']}")
                    print(f"    - Status: {container['status']}")
                    if 'metrics' in container:
                        print(f"    - Requests: {container['metrics'].get('request_count', 0)}")
                        print(f"    - Latency: {container['metrics'].get('avg_latency', 0):.2f}ms")
            else:
                print(f"{YELLOW}[WARN] Response missing provider field{RESET}")
        else:
            if result["status"] == 404:
                print(f"{YELLOW}[WARN] Provider not found (might be normal if no providers registered){RESET}")
            else:
                print(f"{RED}[FAIL] Detailed status failed: {result['error']}{RESET}")

        return result["success"] or result["status"] == 404

async def test_health_overview():
    """Test GET /admin/providers/health-overview"""
    print(f"\n{BLUE}Testing GET /admin/providers/health-overview{RESET}")

    async with aiohttp.ClientSession() as session:
        result = await make_admin_request(session, "GET", "/admin/providers/health-overview")

        if result["success"]:
            print(f"{GREEN}[OK] Health overview endpoint successful{RESET}")
            data = result["data"]
            print(f"  - Overall health: {data.get('overall_health', 'unknown')}")
            print(f"  - Health score: {data.get('health_score', 0):.1f}")
            print(f"  - Active alerts: {data.get('active_alerts', 0)}")
            print(f"  - Critical alerts: {data.get('critical_alerts', 0)}")
        else:
            print(f"{RED}[FAIL] Health overview failed: {result['error']}{RESET}")

        return result["success"]

async def test_containers_performance():
    """Test GET /admin/providers/containers/all"""
    print(f"\n{BLUE}Testing GET /admin/providers/containers/all{RESET}")

    async with aiohttp.ClientSession() as session:
        result = await make_admin_request(session, "GET", "/admin/providers/containers/all")

        if result["success"]:
            print(f"{GREEN}[OK] Containers performance endpoint successful{RESET}")
            data = result["data"]

            if isinstance(data, list):
                print(f"  - Found {len(data)} containers")

                # Show top performers
                for container in data[:3]:
                    print(f"\n  Container: {container['container_id']}")
                    print(f"    - Provider: {container['provider_id']}")
                    print(f"    - Type: {container['container_type']}")
                    print(f"    - Performance score: {container.get('performance_score', 0):.1f}")
                    print(f"    - Rank: #{container.get('rank', 'N/A')}")
            else:
                print(f"{YELLOW}[WARN] Response is not a list{RESET}")
        else:
            print(f"{RED}[FAIL] Containers performance failed: {result['error']}{RESET}")

        return result["success"]

async def test_timeseries_metrics(provider_id: str = None):
    """Test GET /admin/providers/metrics/timeseries"""
    print(f"\n{BLUE}Testing GET /admin/providers/metrics/timeseries{RESET}")

    # Get a provider_id if not provided
    if not provider_id:
        async with aiohttp.ClientSession() as session:
            dashboard_result = await make_admin_request(session, "GET", "/admin/providers/dashboard")
            if dashboard_result["success"] and dashboard_result["data"]["providers"]:
                provider_id = dashboard_result["data"]["providers"][0]["provider_id"]
                print(f"  Using provider_id: {provider_id}")
            else:
                print(f"{YELLOW}[WARN] No providers found to test timeseries{RESET}")
                return True  # Don't fail if no providers

    # Test different metrics
    metrics_to_test = ["requests", "errors", "latency", "cpu", "memory"]

    async with aiohttp.ClientSession() as session:
        for metric in metrics_to_test[:2]:  # Test first 2 metrics
            params = {
                "provider_id": provider_id,
                "metric_name": metric,
                "time_range": "1h",
                "interval": "5m"
            }

            result = await make_admin_request(session, "GET", "/admin/providers/metrics/timeseries", params=params)

            if result["success"]:
                print(f"{GREEN}[OK] Timeseries for {metric} successful{RESET}")
                data = result["data"]
                print(f"  - Metric: {data.get('metric_name')}")
                print(f"  - Time range: {data.get('time_range')}")
                print(f"  - Data points: {len(data.get('data_points', []))}")
            else:
                print(f"{RED}[FAIL] Timeseries for {metric} failed: {result['error']}{RESET}")
                return False

    return True

async def test_realtime_stats():
    """Test GET /admin/providers/realtime/stats"""
    print(f"\n{BLUE}Testing GET /admin/providers/realtime/stats{RESET}")

    async with aiohttp.ClientSession() as session:
        result = await make_admin_request(session, "GET", "/admin/providers/realtime/stats")

        if result["success"]:
            print(f"{GREEN}[OK] Realtime stats endpoint successful{RESET}")
            data = result["data"]
            print(f"  - Requests/sec: {data.get('requests_per_second', 0):.2f}")
            print(f"  - Errors/sec: {data.get('errors_per_second', 0):.2f}")
            print(f"  - Avg latency: {data.get('avg_latency_ms', 0):.2f}ms")
            print(f"  - Active requests: {data.get('active_requests', 0)}")
            print(f"  - Active providers: {data.get('active_providers', 0)}")
            print(f"  - Active containers: {data.get('active_containers', 0)}")
            print(f"  - Trend: {data.get('trending', 'unknown')}")
        else:
            print(f"{RED}[FAIL] Realtime stats failed: {result['error']}{RESET}")

        return result["success"]

async def test_resource_utilization():
    """Test GET /admin/providers/resources/summary"""
    print(f"\n{BLUE}Testing GET /admin/providers/resources/summary{RESET}")

    async with aiohttp.ClientSession() as session:
        result = await make_admin_request(session, "GET", "/admin/providers/resources/summary")

        if result["success"]:
            print(f"{GREEN}[OK] Resource utilization endpoint successful{RESET}")
            data = result["data"]
            print(f"  - CPU cores used: {data.get('total_cpu_cores_used', 0):.2f}")
            print(f"  - Memory GB used: {data.get('total_memory_gb_used', 0):.2f}")
            print(f"  - GPU memory GB used: {data.get('total_gpu_memory_gb_used', 0):.2f}")
            print(f"  - Resource efficiency: {data.get('resource_efficiency', 0):.1f}%")

            # Show provider resource usage
            providers = data.get('providers', [])
            if providers:
                print(f"\n  Top resource consumers:")
                for provider in providers[:3]:
                    print(f"    - {provider.get('provider_name', 'Unknown')}: "
                          f"{provider.get('total_memory', 0):.0f}MB memory")
        else:
            print(f"{RED}[FAIL] Resource utilization failed: {result['error']}{RESET}")

        return result["success"]

async def run_all_tests():
    """Run all endpoint tests"""
    print(f"\n{YELLOW}{'='*60}{RESET}")
    print(f"{YELLOW}Provider Monitoring Dashboard - Endpoint Tests{RESET}")
    print(f"{YELLOW}{'='*60}{RESET}")
    print(f"Base URL: {BASE_URL}")
    print(f"Admin User: {ADMIN_USER}")

    test_results = {}

    # Run each test
    tests = [
        ("Dashboard", test_providers_dashboard),
        ("Detailed Status", test_provider_detailed_status),
        ("Health Overview", test_health_overview),
        ("Containers Performance", test_containers_performance),
        ("Timeseries Metrics", test_timeseries_metrics),
        ("Realtime Stats", test_realtime_stats),
        ("Resource Utilization", test_resource_utilization)
    ]

    for test_name, test_func in tests:
        try:
            test_results[test_name] = await test_func()
        except Exception as e:
            print(f"{RED}[ERROR] {test_name} test crashed: {e}{RESET}")
            print(traceback.format_exc())
            test_results[test_name] = False

    # Summary
    print(f"\n{YELLOW}{'='*60}{RESET}")
    print(f"{YELLOW}Test Summary{RESET}")
    print(f"{YELLOW}{'='*60}{RESET}")

    passed = sum(1 for result in test_results.values() if result)
    total = len(test_results)

    for test_name, result in test_results.items():
        status = f"{GREEN}PASSED{RESET}" if result else f"{RED}FAILED{RESET}"
        print(f"  {test_name}: {status}")

    print(f"\n{YELLOW}Total: {passed}/{total} tests passed{RESET}")

    if passed == total:
        print(f"\n{GREEN}[SUCCESS] All tests passed successfully!{RESET}")
    elif passed > 0:
        print(f"\n{YELLOW}[WARNING] Some tests failed. Please check the output above.{RESET}")
    else:
        print(f"\n{RED}[CRITICAL] All tests failed. Please check if the broker is running.{RESET}")

if __name__ == "__main__":
    # Run tests
    asyncio.run(run_all_tests())