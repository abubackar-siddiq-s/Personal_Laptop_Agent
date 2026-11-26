import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.automation.db_models import init_automation_tables
from app.automation.engine import automation_engine
from app.automation.router import list_automations
from app.core.db import conn

async def run_test():
    init_automation_tables()
    wfs = list_automations()
    assert len(wfs) > 0, "No workflows found"
    wf_id = wfs[0]["id"]
    print(f"Triggering execution of workflow '{wf_id}' ({wfs[0]['name']})...")

    exec_id = await automation_engine.execute_workflow(wf_id, trigger_type="manual")
    print(f"Workflow launched with execution ID: {exec_id}")

    # Wait for execution or approval pause
    for _ in range(30):
        await asyncio.sleep(0.2)
        with conn() as c:
            row = c.execute("SELECT * FROM automation_executions WHERE id = ?", (exec_id,)).fetchone()
            if row and row["status"] in ("completed", "waiting_approval", "failed"):
                print(f"Execution status reached: {row['status']} (Completed steps: {row['completed_steps']})")
                break

    with conn() as c:
        row = c.execute("SELECT * FROM automation_executions WHERE id = ?", (exec_id,)).fetchone()
        assert row is not None
        assert row["status"] in ("completed", "waiting_approval")

        # If waiting for approval, test approval resolution!
        if row["status"] == "waiting_approval":
            appr = c.execute("SELECT * FROM automation_approvals WHERE execution_id = ?", (exec_id,)).fetchone()
            assert appr is not None
            print(f"Approval generated: #{appr['id']} for action '{appr['action_type']}' on target '{appr['target']}'")

            # Resolve approval
            res = await automation_engine.approve_and_resume(appr["id"], "approved")
            print("Approval resolved successfully:", res)
            assert res["success"] is True

    print("ALL WORKFLOW EXECUTION & APPROVAL TESTS PASSED!")

if __name__ == "__main__":
    asyncio.run(run_test())
