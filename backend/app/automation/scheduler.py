from __future__ import annotations
import logging
from typing import Any
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app.core.db import conn

logger = logging.getLogger("app.automation.scheduler")

class AutomationScheduler:
    def __init__(self):
        self._scheduler = BackgroundScheduler(daemon=True)
        self._is_started = False

    def start(self):
        if not self._is_started:
            try:
                self._scheduler.start()
                self._is_started = True
                logger.info("APScheduler BackgroundScheduler started successfully.")
                self.reload_schedules()
            except Exception as e:
                logger.error("Failed to start APScheduler: %s", e)

    def shutdown(self):
        if self._is_started:
            try:
                self._scheduler.shutdown(wait=False)
                self._is_started = False
                logger.info("APScheduler shut down gracefully.")
            except Exception as e:
                logger.error("Error shutting down scheduler: %s", e)

    def reload_schedules(self):
        """Load and schedule all active triggers from SQLite."""
        with conn() as c:
            triggers = c.execute("""
            SELECT t.*, w.enabled as wf_enabled 
            FROM automation_triggers t
            JOIN automation_workflows w ON t.workflow_id = w.id
            WHERE t.enabled = 1 AND w.enabled = 1
            """).fetchall()

        for t in triggers:
            self._register_job(dict(t))

    def _register_job(self, trigger_data: dict[str, Any]):
        job_id = f"job_{trigger_data['id']}"
        self._scheduler.remove_job(job_id) if self._scheduler.get_job(job_id) else None

        trig_type = trigger_data.get("trigger_type")
        cfg = {}
        try:
            import json
            cfg = json.loads(trigger_data.get("config_json", "{}"))
        except Exception:
            pass

        cron_expr = cfg.get("cron")
        interval_mins = cfg.get("interval_minutes")

        def _job_callback():
            from app.automation.engine import automation_engine
            import asyncio
            logger.info("Scheduled trigger firing for workflow %s", trigger_data["workflow_id"])
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(automation_engine.execute_workflow(trigger_data["workflow_id"], trigger_type="schedule"))
                else:
                    asyncio.run(automation_engine.execute_workflow(trigger_data["workflow_id"], trigger_type="schedule"))
            except Exception as ex:
                logger.error("Error executing scheduled workflow: %s", ex)

        if cron_expr:
            try:
                parts = cron_expr.split()
                if len(parts) == 5:
                    trigger = CronTrigger(minute=parts[0], hour=parts[1], day=parts[2], month=parts[3], day_of_week=parts[4])
                    self._scheduler.add_job(_job_callback, trigger, id=job_id, replace_existing=True, max_instances=1)
                    logger.info("Registered cron job %s with expr '%s'", job_id, cron_expr)
            except Exception as e:
                logger.warning("Could not parse cron expression '%s': %s", cron_expr, e)

        elif interval_mins:
            try:
                trigger = IntervalTrigger(minutes=int(interval_mins))
                self._scheduler.add_job(_job_callback, trigger, id=job_id, replace_existing=True, max_instances=1)
                logger.info("Registered interval job %s every %d minutes", job_id, interval_mins)
            except Exception as e:
                logger.warning("Could not set interval trigger: %s", e)

automation_scheduler = AutomationScheduler()
