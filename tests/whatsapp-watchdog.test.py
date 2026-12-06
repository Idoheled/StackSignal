import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('watchdog', Path(__file__).resolve().parents[1] / 'bot/deploy/whatsapp-watchdog.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)


class Recovery(unittest.TestCase):
    def decision(self, state=None, heartbeat=None, now=10000, **options):
        return module.decide(state or {}, heartbeat, now=now, service_active=options.get('active', True), service_age=options.get('age', 1000))

    def test_healthy_and_planned_stop_never_restart(self):
        self.assertEqual(self.decision(heartbeat={'connected': 1, 'heartbeat_at': 9999000})[0], 'healthy')
        self.assertEqual(self.decision(active=False)[0], 'service_grace')
        self.assertEqual(self.decision(age=100)[0], 'service_grace')

    def test_only_sustained_staleness_restarts_with_persistent_backoff(self):
        action, state = self.decision(); self.assertEqual(action, 'connection_grace')
        action, state = self.decision(state, now=10300); self.assertEqual(action, 'restart')
        self.assertEqual(state['attempts'], [10300])
        action, state = self.decision(state, now=10600); self.assertEqual(action, 'retry_limited')
        action, state = self.decision(state, now=10900); self.assertEqual(action, 'restart')
        action, state = self.decision(state, now=11500); self.assertEqual(action, 'restart')
        action, state = self.decision(state, now=12100); self.assertEqual(action, 'retry_limited')
        self.assertEqual(self.decision(state, now=13901)[0], 'restart')

    def test_logout_forbidden_and_replaced_sessions_require_owner(self):
        for code in (401, 403, 440):
            self.assertEqual(self.decision({'unhealthy_since': 0}, {'connected': 0, 'disconnect_code': code})[0], 'owner_action_required')
        self.assertEqual(self.decision({'unhealthy_since': 9000}, {'connected': 0, 'disconnect_code': 408})[0], 'restart')

    def test_recovery_resets_grace_but_not_hourly_restart_budget(self):
        _, state = self.decision({'unhealthy_since': 100, 'attempts': [9500]}, {'connected': 1, 'heartbeat_at': 9999000})
        self.assertNotIn('unhealthy_since', state)
        self.assertEqual(state['attempts'], [9500])
        self.assertEqual(self.decision(state)[0], 'connection_grace')
        self.assertEqual(self.decision({'unhealthy_since': 11000})[0], 'clock_changed')

    def test_live_heartbeat_does_not_hide_failed_device_activity(self):
        heartbeat = {'connected': 1, 'heartbeat_at': 9999000, 'activity_at': 9999000, 'activity_error': 1}
        self.assertEqual(self.decision({'unhealthy_since': 9000}, heartbeat)[0], 'restart')
        heartbeat['activity_error'] = 0
        self.assertEqual(self.decision(heartbeat=heartbeat)[0], 'healthy')
        heartbeat['activity_at'] = 1
        heartbeat['heartbeat_at'] = 99999000
        self.assertEqual(self.decision({'unhealthy_since': 9000}, heartbeat, now=100000)[0], 'restart')

    def test_active_socket_with_blocked_receive_queue_is_not_healthy(self):
        heartbeat = {'connected': 1, 'heartbeat_at': 9999000, 'activity_at': 9999000, 'activity_error': 0, 'receive_ready': 0}
        self.assertEqual(self.decision(heartbeat=heartbeat)[0], 'connection_grace')
        self.assertEqual(self.decision({'unhealthy_since': 9000}, heartbeat)[0], 'restart')
        heartbeat['receive_ready'] = 1
        self.assertEqual(self.decision(heartbeat=heartbeat)[0], 'healthy')


if __name__ == '__main__':
    unittest.main()
