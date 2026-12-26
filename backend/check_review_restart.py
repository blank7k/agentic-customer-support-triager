"""Two-process regression for the 1043 review. No network calls or real accounts."""
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.update(SUPPORT_MODE="store", SUPPORT_MODEL="", LITELLM_LOCAL_MODEL_COST_MAP="True")
from graph import app
from api.services.graph_service import GraphService
from api.services.approval_service import ApprovalService


def pause(path):
    tid = str(uuid4())
    result = GraphService.run_workflow(tid, "My headphones broke. Please refund order 1043.")
    assert result["status"] == "interrupted", result["status"]
    snapshot = app.get_state({"configurable":{"thread_id":tid}}).values
    assert snapshot["approval_required"] and snapshot["order_number"] == "1043"
    path.write_text(json.dumps({"id":str(uuid4()),"conversation_id":tid,"snapshot":snapshot}))


def resume(path):
    for decision, expected in (("approved","approved"),("rejected","declined")):
        row = json.loads(path.read_text())
        tid = row["conversation_id"]
        assert not GraphService.get_thread_state(tid).values
        with patch.object(ApprovalService,"pending",return_value=row), patch("api.services.approval_service.get_supabase_admin_client") as db:
            result = ApprovalService.submit_decision(uuid4(),tid,decision,"test",row["id"])
            assert result["status"] == "completed"
            reply = result["final_response"]
            assert expected in reply and "1043" in reply, reply
            assert ("$89" if decision == "approved" else "No refund was issued") in reply, reply
            db.return_value.rpc.assert_called_once()
            print("Restart replay passed",decision)


if __name__ == "__main__":
    import subprocess
    import tempfile
    if len(sys.argv)==1:
        with tempfile.TemporaryDirectory() as folder:
            for operation in ("pause","resume"):
                subprocess.run([sys.executable,"-B",__file__,operation,str(Path(folder)/"snapshot.json")],check=True)
    else:
        {"pause":pause,"resume":resume}[sys.argv[1]](Path(sys.argv[2]))
