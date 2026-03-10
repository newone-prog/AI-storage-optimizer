import os
import time
from utils.logger import get_logger
from core.ml_models import (
    StoragePredictor,
    FileSafetyClassifier,
    StorageAnomalyDetector,
)

logger = get_logger("AIAdvisor")

# ── Universal Optimization Profile (All-in-One) ───────────────────────
OPTIMIZATION_PROFILE = {
    "label": "Universal Mode",
    "targets": [
        # Gaming
        ("NVIDIA Shader Cache (DXCache)", 0.5),
        ("Steam Download Cache", 1.0),
        ("Epic Games Launcher Cache", 0.5),
        ("DirectX Shader Cache", 0.3),
        # Developer
        ("node_modules (Global)", 2.0),
        ("pip Cache", 0.5),
        ("Conda Cache", 1.0),
        (".gradle Cache", 0.5),
        # Student / Browser
        ("Browser Cache (Chrome)", 0.5),
        ("Browser Cache (Edge)", 0.3),
        ("Downloads Folder", 1.0),
        # Creator
        ("Premiere Pro Cache", 2.0),
        ("After Effects Cache", 1.5),
        ("DaVinci Resolve Cache", 1.0),
        # Artist
        ("Photoshop Temp", 1.0),
        ("Blender Cache", 0.5),
        ("Substance Painter Cache", 0.5),
    ],
    "patterns": [
        # Gaming
        "shadercache",
        "shader",
        "gamemod",
        "replay",
        "recordings",
        "overwolf",
        # Developer
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".gradle",
        "build",
        ".cargo",
        "target",
        # Student
        "downloads",
        "documents",
        "lecture",
        "assignment",
        "notes",
        # Creator
        ".prproj",
        ".aep",
        "render",
        "proxy",
        "export",
        "footage",
        "raw",
        # Artist
        ".psd",
        ".blend",
        ".blend1",
        ".blend2",
        "textures",
        "materials",
        "brushes",
    ],
    "advice": (
        "Clearing shader caches can fix micro-stutters. "
        "Consolidate duplicate node_modules and relocate virtual environments. "
        "Clean duplicate PDFs and organize large lecture recordings. "
        "Remove orphaned render files and compress project backups. "
        "Purge .blend1/.blend2 backup files and deduplicate texture libraries."
    ),
}


class StorageAIAdvisor:
    """
    Central Intelligence Engine orchestrating ML, Security, and Storage heuristics.
    Uses a universal optimization profile combining all personas.
    """

    def __init__(self):
        self.ml_predictor = StoragePredictor()
        self.safety_classifier = FileSafetyClassifier()
        self.anomaly_detector = StorageAnomalyDetector()

        # Load time-series models
        from core.db_tracker import StorageTelemetryDB

        self.telemetry_db = StorageTelemetryDB()

        from core.lstm_predictor import TimeSeriesPredictor

        self.lstm = TimeSeriesPredictor()
        logger.info(
            f"Using unified optimization profile: {OPTIMIZATION_PROFILE['label']}"
        )

    def analyze(
        self,
        scan_results: dict,
        relocatable_results: dict,
        large_orphans: list = None,
        startup_anomalies: list = None,
        dev_envs: list = None,
    ):
        """Analyzes scanned outputs and returns high-confidence recommendations."""
        logger.info("Deep AI Analysis triggered.")
        recommendations = []

        # Calculate globals — scan_results values may be dicts or other types
        total_cache = sum(
            v.get("size", 0)
            for v in scan_results.values()
            if isinstance(v, dict) and v.get("exists")
        )
        total_cache_gb = total_cache / (1024**3)

        large_orphans = large_orphans or []
        startup_anomalies = startup_anomalies or []
        dev_envs = dev_envs or []

        # Load SLM
        from core.slm_processor import SLMProcessor

        slm = SLMProcessor()

        # ── Developer Environment Recommendations ──────────────────────
        from core.dev_analyzer import DevEnvironmentAnalyzer

        dev_recs = DevEnvironmentAnalyzer().generate_recommendations(dev_envs)
        recommendations.extend(dev_recs)

        # ── 1. Stale Cache Prediction ──────────────────────────────────
        known_cache_paths = [
            v.get("path")
            for v in scan_results.values()
            if isinstance(v, dict) and v.get("exists")
        ]
        staleness_score = self.ml_predictor.analyze_staleness(known_cache_paths)

        if staleness_score > 0.5 and total_cache_gb > 0.1:
            recommendations.append(
                {
                    "type": "Stale Cache",
                    "risk": "Low" if staleness_score < 0.8 else "Medium",
                    "confidence": int(staleness_score * 100),
                    "message": slm.generate_explanation(
                        "Stale Cache", "temp directories", total_cache_gb
                    ),
                }
            )

        # ── 2. LSTM Time-Series Prediction ─────────────────────────────
        try:
            import sqlite3

            with sqlite3.connect(self.telemetry_db.db_file) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "SELECT total_c_used FROM storage_snapshots ORDER BY timestamp ASC"
                )
                rows = cursor.fetchall()
                historical_c_used = [r[0] for r in rows]

            if len(historical_c_used) >= 2:
                predicted_7d = self.lstm.train_or_predict(
                    historical_c_used, days_to_predict=7
                )
                growth = predicted_7d - historical_c_used[-1]
                if growth > 5.0:
                    recommendations.append(
                        {
                            "type": "Predictive Critical Alert",
                            "risk": "High",
                            "confidence": 85,
                            "message": f"LSTM Model predicts C: drive usage will grow by {growth:.2f} GB in the next 7 days. Prioritize advanced cleanups.",
                        }
                    )
        except Exception as e:
            logger.error(f"LSTM Integration error: {e}")

        # ── 3. Relocatable Analysis ───────────────────────────────────
        total_adv_gb = sum(
            v.get("size", 0)
            for v in relocatable_results.values()
            if isinstance(v, dict) and v.get("exists")
        ) / (1024**3)
        if total_adv_gb > 2.0:
            recommendations.append(
                {
                    "type": "Bloated Dependencies",
                    "risk": "Medium",
                    "confidence": 95,
                    "message": slm.generate_explanation(
                        "Node/Pip Dependencies", "source folders", total_adv_gb
                    ),
                }
            )

        # ── 4. Anomaly Detection ──────────────────────────────────────
        try:
            scan_items = []
            for key, val in scan_results.items():
                if isinstance(val, dict) and val.get("exists") and val.get("path"):
                    p = val["path"]
                    try:
                        age_days = (time.time() - os.stat(p).st_mtime) / 86400
                    except Exception:
                        age_days = 0
                    scan_items.append(
                        {
                            "path": p,
                            "size": val.get("size", 0),
                            "age_days": age_days,
                            "depth": p.count(os.sep),
                        }
                    )

            anomalies = self.anomaly_detector.detect_anomalies(scan_items)
            for anom in anomalies[:5]:  # Top 5 anomalies
                size_gb = anom["size"] / (1024**3)
                recommendations.append(
                    {
                        "type": "Storage Anomaly",
                        "risk": anom["risk"],
                        "confidence": anom["confidence"],
                        "message": f"⚠ {anom['reason']} ({size_gb:.2f} GB)",
                    }
                )
        except Exception as e:
            logger.error(f"Anomaly detection error: {e}")

        # ── 5. Universal Profile Intelligence ─────────────────────────
        profile = OPTIMIZATION_PROFILE
        profile_hits = []

        for target_name, threshold_gb in profile["targets"]:
            val = scan_results.get(target_name, {})
            if isinstance(val, dict) and val.get("exists"):
                size_gb = val.get("size", 0) / (1024**3)
                if size_gb > threshold_gb:
                    profile_hits.append(f"{target_name}: {size_gb:.1f} GB")

        if profile_hits:
            recommendations.append(
                {
                    "type": f"{profile['label']} Insight",
                    "risk": "Low",
                    "confidence": 92,
                    "message": f"[{profile['label']}] {profile['advice']} Targets: {', '.join(profile_hits)}",
                }
            )

        # ── 6. Gaming Specific ────────────────────────────────────────
        dx_val = scan_results.get("NVIDIA Shader Cache (DXCache)", {})
        dx_size = dx_val.get("size", 0) if isinstance(dx_val, dict) else 0
        if dx_size > 1.5 * (1024**3):
            recommendations.append(
                {
                    "type": "Gaming Anomaly",
                    "risk": "Low",
                    "confidence": 85.5,
                    "message": "NVIDIA DXCache is swollen. Purging forces shader recompilation which often fixes graphical hitches.",
                }
            )

        # ── 7. Critical Disk Alert ────────────────────────────────────
        if total_cache_gb > 25.0:
            recommendations.append(
                {
                    "type": "Critical System Alert",
                    "risk": "High",
                    "confidence": 100.0,
                    "message": f"Terminal Space Depletion ({total_cache_gb:.1f} GB temp data). Risk of Windows Update failure. Cleanup required.",
                }
            )
        elif total_cache_gb > 5.0:
            recommendations.append(
                {
                    "type": "Elevated Cache Usage",
                    "risk": "Medium",
                    "confidence": 90.0,
                    "message": f"Accumulated cache and temp data totals {total_cache_gb:.1f} GB. Consider running Auto Cleanup to reclaim space.",
                }
            )
        elif total_cache_gb > 0.5:
            recommendations.append(
                {
                    "type": "Cache Summary",
                    "risk": "Low",
                    "confidence": 85.0,
                    "message": f"Found {total_cache_gb:.2f} GB of reclaimable cache and temp data across {len(known_cache_paths)} locations.",
                }
            )

        # ── 8. Security Anomalies ─────────────────────────────────────
        for anomaly in startup_anomalies:
            recommendations.append(
                {
                    "type": "Security Persistence Anomaly",
                    "risk": anomaly["risk"],
                    "confidence": 95.0,
                    "message": anomaly["message"],
                }
            )

        # ── 9. Large Orphans ──────────────────────────────────────────
        for orphan in large_orphans:
            size_gb = orphan["size"] / (1024**3)
            recommendations.append(
                {
                    "type": orphan["type"],
                    "risk": "Medium",
                    "confidence": int(orphan["confidence"] * 100),
                    "message": slm.generate_explanation(
                        "Orphaned File", orphan["path"], size_gb
                    ),
                }
            )

        # ── 10. Disk Utilization Check ────────────────────────────────
        try:
            import psutil

            c_usage = psutil.disk_usage("C:\\")
            c_free_gb = c_usage.free / (1024**3)
            c_used_pct = c_usage.percent
            if c_used_pct > 90:
                recommendations.append(
                    {
                        "type": "Disk Space Warning",
                        "risk": "High",
                        "confidence": 99.0,
                        "message": f"C: drive is {c_used_pct:.0f}% full with only {c_free_gb:.1f} GB free. Immediate action recommended to prevent system instability.",
                    }
                )
            elif c_used_pct > 75:
                recommendations.append(
                    {
                        "type": "Disk Utilization Report",
                        "risk": "Medium",
                        "confidence": 90.0,
                        "message": f"C: drive is {c_used_pct:.0f}% utilized ({c_free_gb:.1f} GB free). Consider proactive cleanup to maintain headroom.",
                    }
                )
            else:
                recommendations.append(
                    {
                        "type": "Disk Health Status",
                        "risk": "Low",
                        "confidence": 95.0,
                        "message": f"C: drive utilization is healthy at {c_used_pct:.0f}% ({c_free_gb:.1f} GB free).",
                    }
                )
        except Exception as e:
            logger.error(f"Disk utilization check error: {e}")

        # ── Fallback ──────────────────────────────────────────────────
        if not recommendations:
            recommendations.append(
                {
                    "type": "General Health",
                    "risk": "Low",
                    "confidence": 95.0,
                    "message": "Storage matrices run optimal. No anomalous ML patterns or swollen caches detected.",
                }
            )

        return recommendations
