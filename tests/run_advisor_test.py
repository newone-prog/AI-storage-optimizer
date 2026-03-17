import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(PROJECT_ROOT)
sys.path.insert(0, PROJECT_ROOT)

from core.ai_advisor import StorageAIAdvisor
from core.planner import AutonomousOptimizationPlanner

mock_scan = {
    "NPM Cache": {"exists": True, "path": r"C:\temp\npm", "size": 500 * 1024**2},
    "Temp Dummy": {"exists": True, "path": r"C:\temp\dummy", "size": 200 * 1024**2},
}
mock_adv = {"Node Dev": {"exists": True, "size": 1200 * 1024**2}}

# startup_anomalies: must have 'risk' and 'message' keys (from SecurityAnomalyDetector)
mock_startup_anomalies = [
    {
        "risk": "Medium",
        "message": "Suspicious startup entry detected at HKCU\\Run\\malware.exe",
    }
]

# large_orphans: must have 'type', 'path', 'size', 'confidence' keys (from OrphanDetector)
mock_large_orphans = [
    {
        "type": "Orphaned Installer",
        "path": r"C:\old_setup.exe",
        "size": 800 * 1024**2,
        "confidence": 0.85,
    }
]

print("=" * 60)
print("Initializing StorageAIAdvisor...")
advisor = StorageAIAdvisor()

print("Analyzing...")
recs = advisor.analyze(
    mock_scan,
    mock_adv,
    large_orphans=mock_large_orphans,
    startup_anomalies=mock_startup_anomalies,
    dev_envs=[],
)
print(f"\n--- {len(recs)} Recommendations ---")
for i, r in enumerate(recs, 1):
    print(
        f"  {i}. [{r.get('risk', '?')}] {r.get('type', '?')}: {r.get('message', '')[:80]}"
    )

print("\n" + "=" * 60)
print("Initializing AutonomousOptimizationPlanner...")
planner = AutonomousOptimizationPlanner()

print("Generating plans...")
plans = planner.generate_plans(mock_scan, mock_adv, [])
print(f"\n--- {len(plans)} Plans ---")
for i, p in enumerate(plans, 1):
    print(f"  {i}. {getattr(p, 'title', p)}")

print("\nALL DONE - Pipeline working correctly.")
