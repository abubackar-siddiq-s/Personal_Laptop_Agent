import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.automation.db_models import init_automation_tables
from app.automation.templates import seed_templates, TEMPLATES
from app.automation.engine import automation_engine
from app.automation.integrations import IntegrationsManager
from app.core.db import conn

def test_init():
    print("Initializing automation tables...")
    init_automation_tables()
    print("Seeding templates...")
    seed_templates()

    with conn() as c:
        tpl_count = c.execute("SELECT COUNT(*) FROM automation_templates").fetchone()[0]
        print(f"Templates in DB: {tpl_count} (Expected: {len(TEMPLATES)})")
        assert tpl_count == len(TEMPLATES)

        # Instantiate first template
        first_tpl = TEMPLATES[0]
        print(f"Instantiating template '{first_tpl['name']}'...")
        import json
        c.execute("""
        INSERT INTO automation_workflows (
            id, name, description, category, enabled, status, trigger_type, nodes_json, edges_json
        ) VALUES ('wf_test_email', ?, ?, ?, 1, 'active', 'manual', ?, ?)
        """, (
            first_tpl["name"],
            first_tpl["description"],
            first_tpl["category"],
            json.dumps(first_tpl["nodes"]),
            json.dumps(first_tpl["edges"]),
        ))

    # Test Engine Stats
    stats = automation_engine.get_stats()
    print("Automation Engine Stats:", stats)
    assert stats["total_workflows"] >= 1

    # Test Integrations
    integrations = IntegrationsManager.get_all_integrations()
    print(f"Supported Integrations ({len(integrations)}):", [i["provider"] for i in integrations])
    assert len(integrations) == 6

    # Test Email Queue
    emails = IntegrationsManager.fetch_mock_or_real_emails()
    print(f"Email queue items ({len(emails)}):", [e["subject"] for e in emails])
    assert len(emails) >= 1

    print("ALL AUTOMATION BACKEND INITIALIZATION TESTS PASSED!")

if __name__ == "__main__":
    test_init()
