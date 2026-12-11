import unittest
from collections import defaultdict
from threading import Lock
from unittest.mock import MagicMock

from seaqa_events.seadb_models.models import SchemaTables
from seaqa_events.tasks.issues_counter import CountIssuesTimer
from seaqa_events.utils.seaqa_db import SeaqaDB


class ConnectorIssueStatisticsTests(unittest.TestCase):
    def test_schema_registry_has_no_retired_tables_or_links(self):
        table_names = set(SchemaTables.__dict__)
        self.assertFalse(any('TICKET' in name or 'PORTAL' in name for name in table_names))
        self.assertNotIn('KNOWLEDGE_BASE', table_names)

        for table in SchemaTables.__dict__.values():
            if hasattr(table, 'column'):
                self.assertNotIn('linked_ticket', table.column)

    def test_issue_counter_persists_connector_counts_as_total(self):
        timer = CountIssuesTimer.__new__(CountIssuesTimer)
        timer._pending_lock = MagicMock()
        timer._pending_projects = defaultdict(lambda: {'connection_changed': True})
        timer._upsert_batch_size = 50
        timer.seaqa_db = MagicMock()
        project_uuid = 'a' * 32
        connection_counts = {
            project_uuid: {'org_id': 7, 'connection_issues_count': 12},
        }

        timer._upsert_project_issue_stats(
            {project_uuid: {'connection_changed': True}},
            {},
            connection_counts,
        )

        stats = timer.seaqa_db.upsert_project_issues_statistics_batch.call_args.args[0]
        self.assertEqual(stats[0]['connection_issues_count'], 12)
        self.assertEqual(stats[0]['total_issues_count'], 12)
        self.assertNotIn('ticket_issues_count', stats[0])

    def test_connector_update_events_still_mark_projects_for_recount(self):
        timer = CountIssuesTimer.__new__(CountIssuesTimer)
        timer._pending_lock = Lock()
        timer._pending_projects = timer._new_pending_projects()

        timer._enqueue_connection_project_change({
            'project_uuid': 'a' * 32,
            'type': 'github_issue',
            'added': 1,
        })

        self.assertTrue(timer._pending_projects['a' * 32]['connection_changed'])

    def test_statistics_sql_only_reads_and_writes_connector_totals(self):
        session = MagicMock()
        session_class = MagicMock(return_value=session)
        db = SeaqaDB(session_class)

        db.get_project_issues_statistics_by_uuids(['a' * 32])
        db.upsert_project_issues_statistics_batch([{
            'project_uuid': 'a' * 32,
            'org_id': 7,
            'connection_issues_count': 12,
            'total_issues_count': 12,
            'updated_at': None,
        }])

        sql_statements = [str(call.args[0]) for call in session.execute.call_args_list]
        self.assertTrue(all('ticket_issues_count' not in sql for sql in sql_statements))


if __name__ == '__main__':
    unittest.main()
