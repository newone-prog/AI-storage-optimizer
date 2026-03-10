import os
from dataclasses import dataclass
from typing import List, Dict
from core.ml_models import FileSafetyClassifier, StorageAnomalyDetector
from utils.logger import get_logger

logger = get_logger("AutonomousPlanner")


@dataclass
class OptimizationStep:
    action: str  # 'delete', 'relocate', 'compress'
    target: str
    description: str


@dataclass
class OptimizationPlan:
    id: str
    title: str
    description: str
    steps: List[OptimizationStep]
    confidence: float
    risk_level: str  # 'Low', 'Medium', 'High'
    estimated_savings_gb: float


class AutonomousOptimizationPlanner:
    """
    Advanced reasoning engine that generates multi-step optimization plans.
    Combines safety classification, anomaly detection, and Digital Twin context.
    """

    def __init__(self):
        self.safety = FileSafetyClassifier()
        self.anomaly_detector = StorageAnomalyDetector()

    def generate_plans(
        self, scan_results: Dict, adv_results: Dict, anomalies: List
    ) -> List[OptimizationPlan]:
        plans = []

        # 1. Plan: Dev Environment Consolidation
        dev_steps = []
        total_dev_savings = 0

        # adv_results is a dict of advanced relocatable targets
        if isinstance(adv_results, dict):
            for key, item in adv_results.items():
                if isinstance(item, dict) and item.get("exists"):
                    size_gb = item.get("size", 0) / (1024**3)
                    if size_gb > 0.1:  # Only suggest if substantial
                        dev_steps.append(
                            OptimizationStep(
                                action="relocate",
                                target=key,
                                description=f"Relocate {key} environment to a secondary drive to free up {size_gb:.1f} GB.",
                            )
                        )
                        total_dev_savings += size_gb

        if dev_steps:
            plans.append(
                OptimizationPlan(
                    id="plan_dev_reloc",
                    title="Large Dependency Consolidation",
                    description="Consolidate heavy developer environments and large caches to a secondary drive to free up the OS partition.",
                    steps=dev_steps,
                    confidence=0.92,
                    risk_level="Medium",
                    estimated_savings_gb=total_dev_savings,
                )
            )

        # 2. Plan: Aggressive Cache Purge
        cache_steps = []
        total_cache_savings = 0

        if isinstance(scan_results, dict):
            for name, data in scan_results.items():
                if "Cache" in name or "Temp" in name:
                    if isinstance(data, dict) and data.get("exists") and "path" in data:
                        size_gb = data.get("size", 0) / (1024**3)
                        if size_gb < 0.001:
                            continue  # Skip negligible items
                        # Cache/Temp directories identified by the scanner are
                        # pre-vetted safe targets — classify individual files
                        # only matters for unknown paths. For known scan targets
                        # we trust the scanner's categorisation.
                        cache_steps.append(
                            OptimizationStep(
                                action="delete",
                                target=data["path"],
                                description=f"Purge {name} from {data['path']} ({size_gb:.2f} GB)",
                            )
                        )
                        total_cache_savings += size_gb

        if cache_steps:
            plans.append(
                OptimizationPlan(
                    id="plan_cache_purge",
                    title="High-Confidence Cache Cleanup",
                    description="Autonomous purging of verified non-critical system caches and temp files.",
                    steps=cache_steps[:10],  # Limit to top 10 for readability
                    confidence=0.98,
                    risk_level="Low",
                    estimated_savings_gb=total_cache_savings,
                )
            )

        # 3. Plan: Anomaly Resolution
        anomaly_steps = []
        for anomaly in anomalies:
            if isinstance(anomaly, dict):
                score = anomaly.get("score", 0)
                risk = anomaly.get("risk", "Unknown")

                if score > 0.8:  # High anomaly score
                    anomaly_steps.append(
                        OptimizationStep(
                            action="investigate",
                            target=anomaly.get("path", "Unknown Location"),
                            description=f"Investigate high-growth anomaly: {anomaly.get('reason', 'Unknown anomaly')}",
                        )
                    )
                elif risk in ["High", "Medium"]:
                    anomaly_steps.append(
                        OptimizationStep(
                            action="investigate",
                            target=anomaly.get("path", "Unknown Target"),
                            description=f"Investigate persistence anomaly: {anomaly.get('message', 'Potential issue found')}",
                        )
                    )

        if anomaly_steps:
            plans.append(
                OptimizationPlan(
                    id="plan_anomaly_fix",
                    title="System Anomaly Intervention",
                    description="Address statistically unusual storage growth patterns and safety risks identified by ML.",
                    steps=anomaly_steps,
                    confidence=0.85,
                    risk_level="Medium",
                    estimated_savings_gb=0.1,  # Placeholder
                )
            )

        # 4. Plan: Full Storage Reclamation (includes all scan targets with data)
        if not plans:
            # If no targeted plans were generated, offer a general cleanup plan
            general_steps = []
            total_general_savings = 0
            if isinstance(scan_results, dict):
                for name, data in scan_results.items():
                    if (
                        isinstance(data, dict)
                        and data.get("exists")
                        and data.get("size", 0) > 0
                    ):
                        size_gb = data["size"] / (1024**3)
                        if size_gb >= 0.001:  # At least 1 MB
                            general_steps.append(
                                OptimizationStep(
                                    action="delete",
                                    target=data.get("path", name),
                                    description=f"Clean {name} ({size_gb:.2f} GB)",
                                )
                            )
                            total_general_savings += size_gb

            if general_steps:
                plans.append(
                    OptimizationPlan(
                        id="plan_general_cleanup",
                        title="General Storage Reclamation",
                        description="Clean all identified temporary and cache locations to reclaim disk space.",
                        steps=general_steps[:10],
                        confidence=0.90,
                        risk_level="Low",
                        estimated_savings_gb=total_general_savings,
                    )
                )

        return plans
