"""Manual live smoke test (not collected by pytest: filename lacks test_ prefix).

Boots the API in-process, submits the LRU problem, polls until the
background pipeline converges, then exercises override / list / stats.
"""
import urllib.request
import json
import threading
import time
import uvicorn
from app.main import app

def run_srv():
    uvicorn.run(app, host="127.0.0.1", port=8008, log_level="warning")

t = threading.Thread(target=run_srv, daemon=True)
t.start()
time.sleep(2)

payload = {
    "problem_title": "Production LRU Cache Implementation",
    "problem_description": "Implement high-performance LRU Cache in Python with O(1) operations.",
    "domain": "Software Engineering",
    "constraints": ["Strict O(1) complexity", "Capacity >= 1"],
    "language": "python",
    "blind_mode": False,
    "red_team_enabled": True
}
req = urllib.request.Request(
    "http://127.0.0.1:8008/api/runs",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)

with urllib.request.urlopen(req) as resp:
    data = json.loads(resp.read().decode())
    run_id = data["id"]
    print("RUN CREATED:", run_id)
    print("INITIAL STATUS:", data["status"])

# The pipeline runs in the background: poll until terminal.
deadline = time.time() + 180
while time.time() < deadline:
    with urllib.request.urlopen(f"http://127.0.0.1:8008/api/runs/{run_id}") as resp:
        data = json.loads(resp.read().decode())
    if data["status"] in ("CONVERGED", "FAILED"):
        break
    time.sleep(1)

print("FINAL STATUS:", data["status"])
print("PROPOSALS COUNT:", len(data["proposals"]))
print("CHALLENGES COUNT:", len(data["challenges"]))
print("TEST CASES COUNT:", len(data["test_cases"]))
print("WINNER AGENT:", data["winner_agent_id"])
print("WINNER STATUS:", data["winner_status"])
print("WINNER REASON:", data["winner_reason"])
print("DECISION EVENTS COUNT:", len(data["decision_events"]))

# Test override
override_req = urllib.request.Request(
    f"http://127.0.0.1:8008/api/runs/{run_id}/override",
    data=json.dumps({"new_winner_id": "ARCHITECT", "override_reason": "Enterprise modularity preferred"}).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)
with urllib.request.urlopen(override_req) as resp:
    ov_data = json.loads(resp.read().decode())
    print("OVERRIDDEN WINNER:", ov_data["winner_agent_id"])
    print("OVERRIDDEN STATUS:", ov_data["winner_status"])

# Test replay (fingerprint verification)
replay_req = urllib.request.Request(
    f"http://127.0.0.1:8008/api/runs/{run_id}/replay",
    data=b"{}",
    headers={"Content-Type": "application/json"},
    method="POST"
)
with urllib.request.urlopen(replay_req) as resp:
    rp = json.loads(resp.read().decode())
    print("REPLAY EVENTS:", rp["replayed_count"])
    print("FINGERPRINT MATCHES:", rp["fingerprint"]["matches"])

# Test list runs
with urllib.request.urlopen("http://127.0.0.1:8008/api/runs") as resp:
    runs = json.loads(resp.read().decode())
    print("TOTAL STORED RUNS IN DB:", len(runs))

# Test stats
with urllib.request.urlopen("http://127.0.0.1:8008/api/stats") as resp:
    stats = json.loads(resp.read().decode())
    print("SYSTEM STATS:", stats)
