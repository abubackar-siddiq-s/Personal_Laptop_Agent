from __future__ import annotations
import json
import sqlite3
from typing import Any
from app.core.db import conn

TEMPLATES = [
    {
        "id": "tpl_smart_email",
        "name": "Smart Email Assistant",
        "category": "email",
        "description": "Monitors incoming emails, uses OpenJarvis AI to classify urgency and draft professional responses, saving them as Gmail drafts with approval.",
        "icon": "Mail",
        "estimated_time_saved_min": 45,
        "nodes": [
            {
                "id": "node_trigger",
                "type": "trigger",
                "label": "New Email Received",
                "config": {"trigger_type": "email_event", "provider": "gmail", "filter": "is:unread"},
                "position": {"x": 100, "y": 150},
            },
            {
                "id": "node_ai_classify",
                "type": "ai",
                "label": "AI Urgency & Intent Classification",
                "config": {"action": "classify_email", "categories": ["Urgent", "Work", "Coursework", "Newsletter", "Spam"]},
                "position": {"x": 380, "y": 150},
            },
            {
                "id": "node_cond",
                "type": "condition",
                "label": "Is Actionable & Important?",
                "config": {"operator": "in", "field": "category", "values": ["Urgent", "Work", "Coursework"]},
                "position": {"x": 660, "y": 150},
            },
            {
                "id": "node_ai_reply",
                "type": "ai",
                "label": "Generate Professional Reply Draft",
                "config": {"action": "generate_reply", "tone": "professional", "sender_name": "Abubackar Siddiq S"},
                "position": {"x": 940, "y": 100},
            },
            {
                "id": "node_action_draft",
                "type": "action",
                "label": "Save Gmail Draft (Approval Required)",
                "config": {"action": "create_email_draft", "risk": "medium", "draft_only": True},
                "position": {"x": 1220, "y": 100},
            },
        ],
        "edges": [
            {"id": "e1", "source": "node_trigger", "target": "node_ai_classify"},
            {"id": "e2", "source": "node_ai_classify", "target": "node_cond"},
            {"id": "e3", "source": "node_cond", "target": "node_ai_reply", "label": "Yes"},
            {"id": "e4", "source": "node_ai_reply", "target": "node_action_draft"},
        ],
    },
    {
        "id": "tpl_daily_briefing",
        "name": "Daily AI Morning Briefing",
        "category": "productivity",
        "description": "Runs daily at 8:00 AM. Aggregates upcoming deadlines, unread priorities, ThinkPad health, and generates a personalized executive briefing.",
        "icon": "Sun",
        "estimated_time_saved_min": 20,
        "nodes": [
            {
                "id": "node_trigger",
                "type": "trigger",
                "label": "Every Morning at 8:00 AM",
                "config": {"trigger_type": "schedule", "cron": "0 8 * * *"},
                "position": {"x": 100, "y": 150},
            },
            {
                "id": "node_collect",
                "type": "action",
                "label": "Collect Tasks & System Telemetry",
                "config": {"action": "gather_system_metrics"},
                "position": {"x": 380, "y": 150},
            },
            {
                "id": "node_ai_synth",
                "type": "ai",
                "label": "Synthesize Executive Daily Briefing",
                "config": {"action": "generate_briefing", "user_profile": "Abubackar Siddiq S · Kongu Engineering College"},
                "position": {"x": 660, "y": 150},
            },
            {
                "id": "node_notify",
                "type": "action",
                "label": "Push Notification & In-Chat Card",
                "config": {"action": "send_notification", "channel": "desktop"},
                "position": {"x": 940, "y": 150},
            },
        ],
        "edges": [
            {"id": "e1", "source": "node_trigger", "target": "node_collect"},
            {"id": "e2", "source": "node_collect", "target": "node_ai_synth"},
            {"id": "e3", "source": "node_ai_synth", "target": "node_notify"},
        ],
    },
    {
        "id": "tpl_downloads_organizer",
        "name": "Downloads Folder Organizer",
        "category": "file",
        "description": "Monitors Downloads folder for new files, detects duplicate SHA-256 hashes, categorizes PDFs/Images/Docs, and moves them with full undo history.",
        "icon": "FolderSync",
        "estimated_time_saved_min": 30,
        "nodes": [
            {
                "id": "node_trigger",
                "type": "trigger",
                "label": "New File in Downloads",
                "config": {"trigger_type": "file_event", "folder": "Downloads"},
                "position": {"x": 100, "y": 150},
            },
            {
                "id": "node_hash",
                "type": "action",
                "label": "Calculate SHA-256 & Deduplicate",
                "config": {"action": "deduplicate_file"},
                "position": {"x": 380, "y": 150},
            },
            {
                "id": "node_route",
                "type": "condition",
                "label": "Route by Category",
                "config": {"rules": [
                    {"ext": [".pdf", ".docx", ".txt"], "folder": "Documents"},
                    {"ext": [".png", ".jpg", ".jpeg"], "folder": "Pictures"},
                    {"ext": [".zip", ".tar", ".gz"], "folder": "Archives"}
                ]},
                "position": {"x": 660, "y": 150},
            },
            {
                "id": "node_move",
                "type": "action",
                "label": "Organize & Log History (Quarantine Safe)",
                "config": {"action": "move_file", "risk": "medium"},
                "position": {"x": 940, "y": 150},
            },
        ],
        "edges": [
            {"id": "e1", "source": "node_trigger", "target": "node_hash"},
            {"id": "e2", "source": "node_hash", "target": "node_route"},
            {"id": "e3", "source": "node_route", "target": "node_move"},
        ],
    },
    {
        "id": "tpl_deadline_extractor",
        "name": "Assignment Deadline Extractor",
        "category": "student",
        "description": "Scans course syllabi, assignments, or emails for Kongu Engineering College coursework, extracts due dates, and registers high-priority reminders.",
        "icon": "GraduationCap",
        "estimated_time_saved_min": 40,
        "nodes": [
            {
                "id": "node_trigger",
                "type": "trigger",
                "label": "Coursework Document Drop",
                "config": {"trigger_type": "manual_or_doc"},
                "position": {"x": 100, "y": 150},
            },
            {
                "id": "node_read_doc",
                "type": "action",
                "label": "Parse PDF / DOCX Text",
                "config": {"action": "read_document"},
                "position": {"x": 380, "y": 150},
            },
            {
                "id": "node_ai_deadlines",
                "type": "ai",
                "label": "Extract Tasks, Deadlines & Weights",
                "config": {"action": "extract_deadlines_schema"},
                "position": {"x": 660, "y": 150},
            },
            {
                "id": "node_create_reminders",
                "type": "action",
                "label": "Create Scheduled Reminders",
                "config": {"action": "register_reminders"},
                "position": {"x": 940, "y": 150},
            },
        ],
        "edges": [
            {"id": "e1", "source": "node_trigger", "target": "node_read_doc"},
            {"id": "e2", "source": "node_read_doc", "target": "node_ai_deadlines"},
            {"id": "e3", "source": "node_ai_deadlines", "target": "node_create_reminders"},
        ],
    },
    {
        "id": "tpl_dev_assistant",
        "name": "Developer Git & CI Assistant",
        "category": "dev",
        "description": "Monitors local repository status, runs test suite, analyzes stack traces, and generates conventional Git commit messages for review.",
        "icon": "Terminal",
        "estimated_time_saved_min": 25,
        "nodes": [
            {
                "id": "node_trigger",
                "type": "trigger",
                "label": "Git Status or Manual Trigger",
                "config": {"trigger_type": "dev_event"},
                "position": {"x": 100, "y": 150},
            },
            {
                "id": "node_run_tests",
                "type": "action",
                "label": "Execute Test Suite",
                "config": {"action": "run_unit_tests"},
                "position": {"x": 380, "y": 150},
            },
            {
                "id": "node_ai_commit",
                "type": "ai",
                "label": "Generate Conventional Commit Message",
                "config": {"action": "generate_commit_message"},
                "position": {"x": 660, "y": 150},
            },
            {
                "id": "node_commit_card",
                "type": "action",
                "label": "In-Chat Review & Approval Card",
                "config": {"action": "git_commit_draft", "risk": "high"},
                "position": {"x": 940, "y": 150},
            },
        ],
        "edges": [
            {"id": "e1", "source": "node_trigger", "target": "node_run_tests"},
            {"id": "e2", "source": "node_run_tests", "target": "node_ai_commit"},
            {"id": "e3", "source": "node_ai_commit", "target": "node_commit_card"},
        ],
    },
    {
        "id": "tpl_expense_analyzer",
        "name": "Monthly Expense & Finance Analyzer",
        "category": "finance",
        "description": "Read-only parser for bank statements / CSVs. Categorizes expenses, tracks SIP investment dates, and compiles a privacy-preserving financial dossier.",
        "icon": "TrendingUp",
        "estimated_time_saved_min": 35,
        "nodes": [
            {
                "id": "node_trigger",
                "type": "trigger",
                "label": "Import Bank / CSV Statement",
                "config": {"trigger_type": "file_event", "file_types": [".csv", ".xlsx"]},
                "position": {"x": 100, "y": 150},
            },
            {
                "id": "node_parse_csv",
                "type": "action",
                "label": "Read & Clean Statement Rows",
                "config": {"action": "parse_financial_data"},
                "position": {"x": 380, "y": 150},
            },
            {
                "id": "node_ai_categorize",
                "type": "ai",
                "label": "Categorize Expenses & Flag Outliers",
                "config": {"action": "categorize_finances"},
                "position": {"x": 660, "y": 150},
            },
            {
                "id": "node_gen_report",
                "type": "action",
                "label": "Generate Monthly Financial Summary",
                "config": {"action": "generate_markdown_report"},
                "position": {"x": 940, "y": 150},
            },
        ],
        "edges": [
            {"id": "e1", "source": "node_trigger", "target": "node_parse_csv"},
            {"id": "e2", "source": "node_parse_csv", "target": "node_ai_categorize"},
            {"id": "e3", "source": "node_ai_categorize", "target": "node_gen_report"},
        ],
    },
]

def seed_templates():
    """Populate default templates into SQLite if not present."""
    with conn() as c:
        for t in TEMPLATES:
            c.execute("""
            INSERT OR REPLACE INTO automation_templates (
                id, name, category, description, icon, nodes_json, edges_json, estimated_time_saved_min
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                t["id"],
                t["name"],
                t["category"],
                t["description"],
                t["icon"],
                json.dumps(t["nodes"]),
                json.dumps(t["edges"]),
                t["estimated_time_saved_min"]
            ))
