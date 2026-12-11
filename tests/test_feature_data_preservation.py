import unittest
from collections import defaultdict
from unittest.mock import MagicMock, patch

from seaqa_events.tasks.ai_stats_worker import AIStatsWorker
from seaqa_events.tasks import project_connection_cleaner
from seaqa_events.utils.constant import AIScenario


class FeatureDataPreservationTests(unittest.TestCase):
    def test_chat_usage_remains_in_generic_ai_statistics(self):
        worker = AIStatsWorker.__new__(AIStatsWorker)
        worker.project_org_cache = {'a' * 32: 7}
        worker.project_workspace_owner_cache = {'a' * 32: 'owner@example.com'}
        worker.ai_usage_stats = defaultdict(lambda: defaultdict(lambda: {
            'input_tokens': 0,
            'cached_tokens': 0,
            'output_tokens': 0,
        }))

        with patch('seaqa_events.tasks.ai_stats_worker.AI_PRICES', {'model': {}}):
            worker.save_to_memory({
                'model': 'model',
                'usage': {'prompt_tokens': 12, 'completion_tokens': 3},
                'project_uuid': 'a' * 32,
                'scenario': AIScenario.CHAT.value,
                'session_uuid': 'session-id',
                'org_id': 7,
            })

        self.assertEqual(
            worker.ai_usage_stats['a' * 32][('model', AIScenario.CHAT.value)],
            {'input_tokens': 12, 'cached_tokens': 0, 'output_tokens': 3},
        )

    def test_project_cleanup_preserves_seadb_base(self):
        cleaner = project_connection_cleaner.CleanProjectConnectionsTimer(1, MagicMock())
        cleaner._delete_deleted_project = MagicMock()

        with patch.object(project_connection_cleaner, 'cleanup_deleted_project', return_value={'success': True}), \
                patch.object(project_connection_cleaner, 'SeaDBAPI') as seadb_api:
            cleaner._clear_deleted_project('a' * 32)

        seadb_api.assert_not_called()
        cleaner._delete_deleted_project.assert_called_once_with('a' * 32)

    def test_deleted_project_metadata_cleanup_runs(self):
        session = MagicMock()
        session_class = MagicMock()
        session_class.return_value.__enter__.return_value = session
        cleaner = project_connection_cleaner.CleanProjectConnectionsTimer(1, session_class)

        cleaner._delete_deleted_project('a' * 32)

        executed_sql = [str(call.args[0]) for call in session.execute.call_args_list]
        self.assertIn('DELETE FROM connection_views', executed_sql[0])
        self.assertFalse(any('knowledge_base_views' in sql for sql in executed_sql))
        self.assertTrue(any('DELETE FROM project_connection' in sql for sql in executed_sql))

if __name__ == '__main__':
    unittest.main()
