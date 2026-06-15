# =============================================================================
# Memory Management Container - Task Monitoring Tests
# =============================================================================

import unittest
import asyncio
import json
import time
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, List
import sys
import os

# Add parent directories to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from FastAPI.tasks.task_monitoring import (
    TaskMonitoringService,
    get_latest_task_monitoring,
    get_task_monitoring_history,
    collect_task_metrics
)

# Test configuration
API_BASE_URL = "http://localhost:8000"

class TestTaskMonitoringService(unittest.TestCase):
    """Test cases for TaskMonitoringService"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.service = TaskMonitoringService()
    
    def test_service_initialization(self):
        """Test TaskMonitoringService initialization"""
        self.assertIsNotNone(self.service)
        self.assertIsNotNone(self.service.celery_app)
        self.assertIsNotNone(self.service.inspector)
    
    def test_get_active_tasks(self):
        """Test getting active tasks"""
        active_tasks = self.service.get_active_tasks()
        
        # Verify response structure
        self.assertIsInstance(active_tasks, dict)
        self.assertIn('workers', active_tasks)
        self.assertIn('total_tasks', active_tasks)
        self.assertIn('tasks', active_tasks)
        self.assertIn('timestamp', active_tasks)
        
        # Verify data types
        self.assertIsInstance(active_tasks['workers'], int)
        self.assertIsInstance(active_tasks['total_tasks'], int)
        self.assertIsInstance(active_tasks['tasks'], list)
        
        # If there are tasks, verify task structure
        if active_tasks['tasks']:
            task = active_tasks['tasks'][0]
            self.assertIn('task_id', task)
            self.assertIn('task_name', task)
            self.assertIn('worker', task)
    
    def test_get_scheduled_tasks(self):
        """Test getting scheduled tasks"""
        scheduled_tasks = self.service.get_scheduled_tasks()
        
        # Verify response structure
        self.assertIsInstance(scheduled_tasks, dict)
        self.assertIn('workers', scheduled_tasks)
        self.assertIn('total_tasks', scheduled_tasks)
        self.assertIn('tasks', scheduled_tasks)
        self.assertIn('timestamp', scheduled_tasks)
    
    def test_get_worker_stats(self):
        """Test getting worker statistics"""
        worker_stats = self.service.get_worker_stats()
        
        # Verify response structure
        self.assertIsInstance(worker_stats, dict)
        self.assertIn('workers', worker_stats)
        self.assertIn('stats', worker_stats)
        self.assertIn('timestamp', worker_stats)
        
        # If there are workers, verify worker stats structure
        if worker_stats['stats']:
            for worker_name, stats in worker_stats['stats'].items():
                self.assertIsInstance(worker_name, str)
                self.assertIsInstance(stats, dict)
                self.assertIn('total_tasks', stats)
                self.assertIn('pool', stats)
                self.assertIn('clock', stats)
                self.assertIn('pid', stats)
    
    def test_get_queue_lengths(self):
        """Test getting queue lengths"""
        queue_lengths = self.service.get_queue_lengths()
        
        # Verify response structure
        self.assertIsInstance(queue_lengths, dict)
        self.assertIn('total_queued', queue_lengths)
        self.assertIn('queues', queue_lengths)
        self.assertIn('timestamp', queue_lengths)
        
        # Verify data types
        self.assertIsInstance(queue_lengths['total_queued'], int)
        self.assertIsInstance(queue_lengths['queues'], dict)
    
    def test_get_registered_tasks(self):
        """Test getting registered tasks"""
        registered_tasks = self.service.get_registered_tasks()
        
        # Verify response structure
        self.assertIsInstance(registered_tasks, dict)
        self.assertIn('workers', registered_tasks)
        self.assertIn('total_unique_tasks', registered_tasks)
        self.assertIn('tasks', registered_tasks)
        self.assertIn('timestamp', registered_tasks)
        
        # Verify data types
        self.assertIsInstance(registered_tasks['workers'], int)
        self.assertIsInstance(registered_tasks['total_unique_tasks'], int)
        self.assertIsInstance(registered_tasks['tasks'], list)
    
    def test_get_comprehensive_status(self):
        """Test getting comprehensive status"""
        status = self.service.get_comprehensive_status()
        
        # Verify response structure
        self.assertIsInstance(status, dict)
        self.assertIn('summary', status)
        self.assertIn('active_tasks', status)
        self.assertIn('scheduled_tasks', status)
        self.assertIn('worker_stats', status)
        self.assertIn('queue_lengths', status)
        self.assertIn('registered_tasks', status)
        
        # Verify summary structure
        summary = status['summary']
        self.assertIn('timestamp', summary)
        self.assertIn('total_workers', summary)
        self.assertIn('active_tasks', summary)
        self.assertIn('scheduled_tasks', summary)
        self.assertIn('queued_tasks', summary)
        self.assertIn('registered_tasks', summary)
        self.assertIn('healthy', summary)
        self.assertIn('status', summary)
        
        # Verify health status is boolean
        self.assertIsInstance(summary['healthy'], bool)


class TestTaskMonitoringAPI(unittest.TestCase):
    """Test cases for Task Monitoring API endpoints"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.api_url = API_BASE_URL
        self.timeout = 30
    
    def test_health_endpoint(self):
        """Test task monitoring health endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/health", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('timestamp', data)
        self.assertIn('message', data)
        self.assertIn('workers', data)
        self.assertIn('system_healthy', data)
        
        # Verify data types
        self.assertIsInstance(data['workers'], int)
        self.assertIsInstance(data['system_healthy'], bool)
    
    def test_overview_endpoint(self):
        """Test task monitoring overview endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('source', data)
        self.assertIn('message', data)
        
        # Verify data structure
        task_data = data['data']
        self.assertIn('summary', task_data)
        self.assertIn('active_tasks', task_data)
        self.assertIn('scheduled_tasks', task_data)
        self.assertIn('worker_stats', task_data)
        self.assertIn('queue_lengths', task_data)
        self.assertIn('registered_tasks', task_data)
    
    def test_summary_endpoint(self):
        """Test task monitoring summary endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/summary", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('message', data)
        
        # Verify summary data
        summary = data['data']
        self.assertIn('timestamp', summary)
        self.assertIn('total_workers', summary)
        self.assertIn('active_tasks', summary)
        self.assertIn('scheduled_tasks', summary)
        self.assertIn('queued_tasks', summary)
        self.assertIn('healthy', summary)
        self.assertIn('status', summary)
    
    def test_workers_endpoint(self):
        """Test workers statistics endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/workers", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('message', data)
        
        # Verify worker stats structure
        worker_data = data['data']
        self.assertIn('workers', worker_data)
        self.assertIn('stats', worker_data)
        self.assertIn('timestamp', worker_data)
    
    def test_active_tasks_endpoint(self):
        """Test active tasks endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/tasks/active", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('message', data)
        
        # Verify active tasks structure
        active_data = data['data']
        self.assertIn('workers', active_data)
        self.assertIn('total_tasks', active_data)
        self.assertIn('tasks', active_data)
        self.assertIn('timestamp', active_data)
    
    def test_scheduled_tasks_endpoint(self):
        """Test scheduled tasks endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/tasks/scheduled", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('message', data)
    
    def test_registered_tasks_endpoint(self):
        """Test registered tasks endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/tasks/registered", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('message', data)
        
        # Verify registered tasks structure
        registered_data = data['data']
        self.assertIn('workers', registered_data)
        self.assertIn('total_unique_tasks', registered_data)
        self.assertIn('tasks', registered_data)
        self.assertIn('timestamp', registered_data)
        
        # Should have some registered tasks
        self.assertGreater(registered_data['total_unique_tasks'], 0)
        self.assertGreater(len(registered_data['tasks']), 0)
        
        # Verify expected tasks are registered
        expected_tasks = [
            'monitoring_tasks.database_health_check',
            'monitoring_tasks.user_statistics_scan',
            'task_monitoring.collect_task_metrics'
        ]
        
        for expected_task in expected_tasks:
            self.assertIn(expected_task, registered_data['tasks'])
    
    def test_queues_endpoint(self):
        """Test queues endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/queues", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('message', data)
        
        # Verify queue data structure
        queue_data = data['data']
        self.assertIn('total_queued', queue_data)
        self.assertIn('queues', queue_data)
        self.assertIn('timestamp', queue_data)
    
    def test_beat_schedule_endpoint(self):
        """Test beat schedule endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/beat", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('message', data)
        
        # Verify beat schedule structure
        beat_data = data['data']
        self.assertIn('schedule', beat_data)
        self.assertIn('total_scheduled_tasks', beat_data)
        self.assertIn('timestamp', beat_data)
        
        # Verify expected scheduled tasks
        schedule = beat_data['schedule']
        expected_schedules = [
            'database-health-check',
            'user-statistics-scan',
            'task-monitoring-collection'
        ]
        
        for expected_schedule in expected_schedules:
            self.assertIn(expected_schedule, schedule)
            self.assertIn('task', schedule[expected_schedule])
            self.assertIn('schedule', schedule[expected_schedule])
            self.assertIn('enabled', schedule[expected_schedule])
    
    def test_history_endpoint(self):
        """Test history endpoint"""
        response = requests.get(f"{self.api_url}/task-monitoring/history", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('message', data)
        
        # Verify history data structure
        history_data = data['data']
        self.assertIn('history', history_data)
        self.assertIn('count', history_data)
        self.assertIn('hours', history_data)
        
        # Test with custom hours parameter
        response = requests.get(f"{self.api_url}/task-monitoring/history?hours=1", timeout=self.timeout)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['data']['hours'], 1)
    
    def test_refresh_endpoint(self):
        """Test refresh endpoint"""
        response = requests.post(f"{self.api_url}/task-monitoring/refresh", timeout=self.timeout)
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        # Verify response structure
        self.assertIn('status', data)
        self.assertIn('data', data)
        self.assertIn('message', data)
        self.assertIn('refreshed_at', data)
        
        # Verify the data was refreshed
        self.assertEqual(data['status'], 'success')
        self.assertIn('summary', data['data'])
    
    def test_task_details_endpoint(self):
        """Test task details endpoint"""
        # First get active tasks to find a task ID
        response = requests.get(f"{self.api_url}/task-monitoring/tasks/active", timeout=self.timeout)
        self.assertEqual(response.status_code, 200)
        active_tasks = response.json()['data']['tasks']
        
        if active_tasks:
            # Test with an actual task ID
            task_id = active_tasks[0]['task_id']
            response = requests.get(f"{self.api_url}/task-monitoring/tasks/{task_id}", timeout=self.timeout)
            self.assertEqual(response.status_code, 200)
            data = response.json()
            
            self.assertIn('status', data)
            self.assertIn('data', data)
            self.assertIn('message', data)
            
            task_data = data['data']
            self.assertIn('found', task_data)
            self.assertIn('state', task_data)
            
            if task_data['found']:
                self.assertIn('task', task_data)
                self.assertIsNotNone(task_data['task'])
        
        # Test with non-existent task ID
        response = requests.get(f"{self.api_url}/task-monitoring/tasks/non-existent-id", timeout=self.timeout)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        self.assertEqual(data['data']['found'], False)
        self.assertEqual(data['data']['state'], 'not_found')


class TestTaskMonitoringIntegration(unittest.TestCase):
    """Integration tests for task monitoring system"""
    
    def test_full_monitoring_cycle(self):
        """Test a full monitoring cycle"""
        print("\n🚀 Testing full task monitoring cycle...")
        
        # 1. Test service functionality
        service = TaskMonitoringService()
        comprehensive_status = service.get_comprehensive_status()
        
        self.assertIsInstance(comprehensive_status, dict)
        self.assertIn('summary', comprehensive_status)
        
        print(f"✅ Service test passed - {comprehensive_status['summary']['total_workers']} workers found")
        
        # 2. Test API endpoints
        api_url = API_BASE_URL
        
        # Test health endpoint
        response = requests.get(f"{api_url}/task-monitoring/health", timeout=30)
        self.assertEqual(response.status_code, 200)
        health_data = response.json()
        
        print(f"✅ Health endpoint test passed - System healthy: {health_data['system_healthy']}")
        
        # Test overview endpoint
        response = requests.get(f"{api_url}/task-monitoring/", timeout=30)
        self.assertEqual(response.status_code, 200)
        overview_data = response.json()
        
        print(f"✅ Overview endpoint test passed - Source: {overview_data['source']}")
        
        # Test refresh functionality
        response = requests.post(f"{api_url}/task-monitoring/refresh", timeout=30)
        self.assertEqual(response.status_code, 200)
        refresh_data = response.json()
        
        print(f"✅ Refresh endpoint test passed - Refreshed at: {refresh_data['refreshed_at']}")
        
        # 3. Verify data consistency
        summary_from_overview = overview_data['data']['summary']
        summary_from_refresh = refresh_data['data']['summary']
        
        # Both should have the same structure
        for key in ['total_workers', 'healthy', 'status']:
            self.assertIn(key, summary_from_overview)
            self.assertIn(key, summary_from_refresh)
        
        print("✅ Data consistency test passed")
        
        # 4. Test beat schedule
        response = requests.get(f"{api_url}/task-monitoring/beat", timeout=30)
        self.assertEqual(response.status_code, 200)
        beat_data = response.json()
        
        expected_tasks = ['database-health-check', 'user-statistics-scan', 'task-monitoring-collection']
        for task in expected_tasks:
            self.assertIn(task, beat_data['data']['schedule'])
        
        print(f"✅ Beat schedule test passed - {len(beat_data['data']['schedule'])} scheduled tasks found")
        
        print("🎉 Full monitoring cycle test completed successfully!")


def run_task_monitoring_tests():
    """Run all task monitoring tests"""
    print("=" * 80)
    print("🧪 TASK MONITORING SYSTEM TESTS")
    print("=" * 80)
    
    # Create test suites
    service_suite = unittest.TestLoader().loadTestsFromTestCase(TestTaskMonitoringService)
    api_suite = unittest.TestLoader().loadTestsFromTestCase(TestTaskMonitoringAPI)
    integration_suite = unittest.TestLoader().loadTestsFromTestCase(TestTaskMonitoringIntegration)
    
    # Combine all suites
    full_suite = unittest.TestSuite([service_suite, api_suite, integration_suite])
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(full_suite)
    
    # Print summary
    print("\n" + "=" * 80)
    print("📊 TEST SUMMARY")
    print("=" * 80)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success rate: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
    
    if result.failures:
        print("\n❌ FAILURES:")
        for test, failure in result.failures:
            print(f"  - {test}: {failure}")
    
    if result.errors:
        print("\n💥 ERRORS:")
        for test, error in result.errors:
            print(f"  - {test}: {error}")
    
    if not result.failures and not result.errors:
        print("\n🎉 ALL TESTS PASSED!")
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_task_monitoring_tests()
    exit(0 if success else 1) 