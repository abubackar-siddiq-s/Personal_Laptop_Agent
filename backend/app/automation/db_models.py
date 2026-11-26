from __future__ import annotations
import sqlite3
from typing import Any
from app.core.db import conn

def init_automation_tables():
    """Create all SQLite tables required for the Automation Center engine with WAL mode."""
    with conn() as c:
        # 1. Workflows Table
        c.execute("""
        CREATE TABLE IF NOT EXISTS automation_workflows (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            category TEXT DEFAULT 'general',
            enabled INTEGER DEFAULT 1,
            status TEXT DEFAULT 'active',
            trigger_type TEXT DEFAULT 'manual',
            nodes_json TEXT NOT NULL,
            edges_json TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            last_run_at TEXT,
            total_runs INTEGER DEFAULT 0,
            success_runs INTEGER DEFAULT 0,
            failed_runs INTEGER DEFAULT 0
        );
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_workflows_enabled ON automation_workflows(enabled, status);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_workflows_category ON automation_workflows(category);")

        # 2. Triggers Table
        c.execute("""
        CREATE TABLE IF NOT EXISTS automation_triggers (
            id TEXT PRIMARY KEY,
            workflow_id TEXT NOT NULL,
            trigger_type TEXT NOT NULL,
            config_json TEXT NOT NULL,
            enabled INTEGER DEFAULT 1,
            last_triggered_at TEXT,
            next_trigger_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (workflow_id) REFERENCES automation_workflows(id) ON DELETE CASCADE
        );
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_triggers_workflow ON automation_triggers(workflow_id);")

        # 3. Executions Table
        c.execute("""
        CREATE TABLE IF NOT EXISTS automation_executions (
            id TEXT PRIMARY KEY,
            workflow_id TEXT NOT NULL,
            trigger_type TEXT NOT NULL,
            status TEXT DEFAULT 'running',
            started_at TEXT DEFAULT CURRENT_TIMESTAMP,
            completed_at TEXT,
            duration_ms REAL DEFAULT 0,
            total_steps INTEGER DEFAULT 0,
            completed_steps INTEGER DEFAULT 0,
            current_node_id TEXT,
            model_used TEXT,
            tokens_used INTEGER DEFAULT 0,
            error TEXT,
            result_summary TEXT,
            context_json TEXT,
            FOREIGN KEY (workflow_id) REFERENCES automation_workflows(id) ON DELETE CASCADE
        );
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_executions_workflow ON automation_executions(workflow_id, status);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_executions_started ON automation_executions(started_at);")

        # 4. Execution Steps Table
        c.execute("""
        CREATE TABLE IF NOT EXISTS automation_execution_steps (
            id TEXT PRIMARY KEY,
            execution_id TEXT NOT NULL,
            node_id TEXT NOT NULL,
            node_type TEXT NOT NULL,
            node_label TEXT,
            status TEXT NOT NULL,
            started_at TEXT DEFAULT CURRENT_TIMESTAMP,
            completed_at TEXT,
            duration_ms REAL DEFAULT 0,
            input_json TEXT,
            output_json TEXT,
            error TEXT,
            FOREIGN KEY (execution_id) REFERENCES automation_executions(id) ON DELETE CASCADE
        );
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_exec_steps ON automation_execution_steps(execution_id, node_id);")

        # 5. Automation Approvals Table
        c.execute("""
        CREATE TABLE IF NOT EXISTS automation_approvals (
            id TEXT PRIMARY KEY,
            execution_id TEXT NOT NULL,
            workflow_id TEXT NOT NULL,
            node_id TEXT NOT NULL,
            action_type TEXT NOT NULL,
            risk_level TEXT DEFAULT 'medium',
            description TEXT NOT NULL,
            target TEXT NOT NULL,
            proposed_changes TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            expires_at TEXT NOT NULL,
            decision_by TEXT,
            decided_at TEXT,
            FOREIGN KEY (execution_id) REFERENCES automation_executions(id) ON DELETE CASCADE
        );
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_auto_approvals_status ON automation_approvals(status);")

        # 6. Integrations Table
        c.execute("""
        CREATE TABLE IF NOT EXISTS automation_integrations (
            provider TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            status TEXT DEFAULT 'disconnected',
            auth_type TEXT NOT NULL,
            config_json TEXT,
            last_sync_at TEXT,
            error TEXT,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)

        # 7. Execution Logs Table
        c.execute("""
        CREATE TABLE IF NOT EXISTS automation_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workflow_id TEXT,
            execution_id TEXT,
            level TEXT DEFAULT 'info',
            message TEXT NOT NULL,
            detail_json TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_auto_logs_exec ON automation_logs(execution_id);")

        # 8. Templates Table
        c.execute("""
        CREATE TABLE IF NOT EXISTS automation_templates (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            icon TEXT,
            nodes_json TEXT NOT NULL,
            edges_json TEXT NOT NULL,
            estimated_time_saved_min INTEGER DEFAULT 15,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
