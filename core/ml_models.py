import os
import time
import numpy as np
from utils.logger import get_logger

logger = get_logger("MLModels")

# ── Protected system paths that must never be touched ──────────────────
PROTECTED_PATHS = {
    os.path.normpath(r"C:\Windows\System32"),
    os.path.normpath(r"C:\Windows\WinSxS"),
    os.path.normpath(r"C:\Windows\SysWOW64"),
    os.path.normpath(r"C:\ProgramData\Microsoft"),
}

SAFE_EXTENSIONS = {
    '.tmp', '.log', '.bak', '.old', '.dmp', '.etl',
    '.cache', '.thumbs', '.pyc', '.pyo',
}

LOW_RISK_EXTENSIONS = {
    '.zip', '.rar', '.7z', '.iso', '.tar', '.gz',
    '.mp4', '.mkv', '.avi', '.mov',
    '.safetensors', '.bin', '.onnx', '.pt',
}

CRITICAL_EXTENSIONS = {
    '.sys', '.dll', '.exe', '.msi', '.cat',
    '.inf', '.drv', '.ocx',
}


class StoragePredictor:
    """Local heuristic models for cache staleness and basic risk scoring."""

    def __init__(self):
        self.now = time.time()
        self.days_threshold_stale = 180  # 6 months

    def analyze_staleness(self, file_paths: list) -> float:
        """
        Calculates a 'Staleness Score' from 0.0 to 1.0.
        Compares modification time vs access time.
        """
        if not file_paths:
            return 0.0

        stale_count = 0
        total_examined = 0

        for fp in file_paths:
            if not fp or not os.path.exists(fp):
                continue
            try:
                stat = os.stat(fp)
                mtime = stat.st_mtime
                atime = stat.st_atime
                if (self.now - mtime) > (self.days_threshold_stale * 86400):
                    if (self.now - atime) > (self.days_threshold_stale * 86400):
                        stale_count += 1
                total_examined += 1
            except Exception:
                pass

        if total_examined == 0:
            return 0.0
        return stale_count / total_examined

    def score_risk(self, folder_path: str, is_system_path: bool) -> tuple[str, float]:
        """Returns Risk Level (Low/Medium/High) and AI Confidence (0-100%)."""
        if is_system_path:
            return "High", 99.0
        if "Temp" in folder_path or "Cache" in folder_path:
            return "Low", 95.0
        if ".cache" in folder_path.lower():
            return "Low", 85.0
        return "Medium", 50.0


class FileSafetyClassifier:
    """
    Random-Forest-based file safety classifier.
    Classifies files into: Safe to Delete, Low Risk, Medium Risk, Critical System.
    Uses features: extension type, folder type, file size, days since access, cache pattern match.
    """

    LABELS = ["Safe to Delete", "Low Risk", "Medium Risk", "Critical System"]

    def __init__(self):
        self._model = None
        self._trained = False

    def _build_features(self, file_path: str) -> np.ndarray:
        """Extract a feature vector from a single file path."""
        ext = os.path.splitext(file_path)[1].lower()
        norm = os.path.normpath(file_path)

        # Feature 1: Extension risk category (0=safe, 1=low, 2=unknown, 3=critical)
        if ext in SAFE_EXTENSIONS:
            ext_cat = 0.0
        elif ext in LOW_RISK_EXTENSIONS:
            ext_cat = 1.0
        elif ext in CRITICAL_EXTENSIONS:
            ext_cat = 3.0
        else:
            ext_cat = 2.0

        # Feature 2: Is inside a protected system path? (0/1)
        is_protected = 1.0 if any(norm.startswith(p) for p in PROTECTED_PATHS) else 0.0

        # Feature 3: File size in MB
        try:
            size_mb = os.path.getsize(file_path) / (1024 ** 2)
        except Exception:
            size_mb = 0.0

        # Feature 4: Days since last access
        try:
            atime = os.stat(file_path).st_atime
            days_since_access = (time.time() - atime) / 86400.0
        except Exception:
            days_since_access = 0.0

        # Feature 5: Cache/Temp pattern match (0/1)
        lower = file_path.lower()
        cache_pattern = 1.0 if any(p in lower for p in ['cache', 'temp', 'tmp', '.bak', 'shader', 'logs']) else 0.0

        # Feature 6: Is inside user profile vs system (0=system, 1=user)
        is_user = 1.0 if 'users' in lower or 'appdata' in lower else 0.0

        return np.array([ext_cat, is_protected, size_mb, days_since_access, cache_pattern, is_user])

    def _ensure_model(self):
        """Lazily build and train the Random Forest on synthetic labeled data."""
        if self._trained:
            return
        try:
            from sklearn.ensemble import RandomForestClassifier
        except ImportError:
            logger.warning("scikit-learn not available – falling back to heuristic classification.")
            self._trained = True  # Prevent retries
            return

        logger.info("Training File Safety Classifier (Random Forest)...")

        # Synthetic training data encoding our domain expertise:
        # [ext_cat, is_protected, size_mb, days_since_access, cache_pattern, is_user]
        #  Label: 0=Safe, 1=Low, 2=Medium, 3=Critical
        X = np.array([
            # Safe to Delete
            [0, 0, 5,   300, 1, 1],  # .tmp in user cache, stale
            [0, 0, 0.1, 400, 1, 1],  # .log in user cache
            [0, 0, 50,  200, 1, 1],  # .cache, large, stale
            [0, 0, 2,   100, 1, 1],  # .pyc in user folder
            [0, 0, 0.5, 500, 1, 1],  # .bak, very old
            # Low Risk
            [1, 0, 200, 60,  0, 1],  # .zip in user, somewhat recent
            [1, 0, 4000,30,  0, 1],  # .iso in user, recent
            [1, 0, 700, 90,  0, 1],  # .mp4 in user
            [2, 0, 10,  180, 1, 1],  # unknown ext in cache folder
            [1, 0, 500, 120, 0, 1],  # .safetensors in user
            # Medium Risk
            [2, 0, 50,  30,  0, 1],  # unknown ext, user, recent
            [2, 0, 100, 10,  0, 1],  # unknown ext, very recent
            [2, 0, 20,  5,   0, 0],  # unknown ext, system area, very recent
            [1, 0, 300, 5,   0, 0],  # archive in system area
            [2, 0, 80,  45,  0, 1],  # unknown, moderate age
            # Critical System
            [3, 1, 5,   2,   0, 0],  # .dll in System32
            [3, 1, 1,   1,   0, 0],  # .sys in System32
            [3, 1, 0.5, 0,   0, 0],  # .exe in protected path
            [3, 0, 2,   10,  0, 0],  # .dll in program files
            [3, 1, 10,  5,   0, 0],  # .cat in WinSxS
        ], dtype=np.float64)

        y = np.array([0,0,0,0,0, 1,1,1,1,1, 2,2,2,2,2, 3,3,3,3,3])

        self._model = RandomForestClassifier(
            n_estimators=50, max_depth=6, random_state=42, class_weight='balanced'
        )
        self._model.fit(X, y)
        self._trained = True
        logger.info("File Safety Classifier trained successfully.")

    def classify(self, file_path: str) -> dict:
        """
        Classify a single file.
        Returns: { 'label': str, 'confidence': float, 'risk_index': int }
        """
        self._ensure_model()
        features = self._build_features(file_path).reshape(1, -1)

        if self._model is None:
            # Heuristic fallback
            ext = os.path.splitext(file_path)[1].lower()
            norm = os.path.normpath(file_path)
            if any(norm.startswith(p) for p in PROTECTED_PATHS) or ext in CRITICAL_EXTENSIONS:
                return {"label": "Critical System", "confidence": 99.0, "risk_index": 3}
            if ext in SAFE_EXTENSIONS:
                return {"label": "Safe to Delete", "confidence": 90.0, "risk_index": 0}
            if ext in LOW_RISK_EXTENSIONS:
                return {"label": "Low Risk", "confidence": 75.0, "risk_index": 1}
            return {"label": "Medium Risk", "confidence": 50.0, "risk_index": 2}

        pred = self._model.predict(features)[0]
        proba = self._model.predict_proba(features)[0]
        confidence = float(np.max(proba) * 100)

        return {
            "label": self.LABELS[pred],
            "confidence": round(confidence, 1),
            "risk_index": int(pred),
        }

    def classify_batch(self, file_paths: list) -> list:
        """Classify many files at once for performance."""
        self._ensure_model()
        if not file_paths:
            return []

        features = np.array([self._build_features(fp) for fp in file_paths])

        if self._model is None:
            return [self.classify(fp) for fp in file_paths]

        preds = self._model.predict(features)
        probas = self._model.predict_proba(features)

        results = []
        for i, fp in enumerate(file_paths):
            results.append({
                "path": fp,
                "label": self.LABELS[preds[i]],
                "confidence": round(float(np.max(probas[i])) * 100, 1),
                "risk_index": int(preds[i]),
            })
        return results


class StorageAnomalyDetector:
    """
    Isolation-Forest-based anomaly detector for storage.
    Detects: huge temp files, hidden storage hogs, suspicious files.
    """

    def __init__(self):
        self._model = None
        self._fitted = False

    def _extract_features(self, file_info: dict) -> np.ndarray:
        """
        Expects dict with keys: 'size' (bytes), 'age_days', 'depth' (folder nesting level).
        """
        size_mb = file_info.get('size', 0) / (1024 ** 2)
        age_days = file_info.get('age_days', 0)
        depth = file_info.get('depth', 0)
        return np.array([size_mb, age_days, depth])

    def _ensure_model(self):
        if self._fitted:
            return
        try:
            from sklearn.ensemble import IsolationForest
        except ImportError:
            logger.warning("scikit-learn not available – anomaly detection disabled.")
            self._fitted = True
            return

        self._model = IsolationForest(
            n_estimators=100, contamination=0.05, random_state=42
        )
        self._fitted = True
        logger.info("Storage Anomaly Detector (Isolation Forest) initialized.")

    def detect_anomalies(self, file_list: list[dict]) -> list[dict]:
        """
        Scans a directory listing for anomalous files.
        Each item in file_list: {'path': str, 'size': int, 'age_days': float, 'depth': int}
        Returns list of anomalies.
        """
        self._ensure_model()
        if not file_list or self._model is None:
            return self._heuristic_fallback(file_list)

        features = np.array([self._extract_features(f) for f in file_list])

        # Fit on the dataset itself (unsupervised)
        self._model.fit(features)
        scores = self._model.decision_function(features)
        predictions = self._model.predict(features)

        anomalies = []
        for i, item in enumerate(file_list):
            if predictions[i] == -1:  # Anomaly
                anomalies.append({
                    "path": item['path'],
                    "size": item['size'],
                    "anomaly_score": round(float(-scores[i]), 3),
                    "reason": self._explain_anomaly(item, -scores[i]),
                    "risk": "High" if -scores[i] > 0.3 else "Medium",
                    "confidence": min(99.0, round(float(-scores[i]) * 200, 1)),
                })
        # Sort by anomaly_score descending
        anomalies.sort(key=lambda x: x['anomaly_score'], reverse=True)
        return anomalies

    def _explain_anomaly(self, item: dict, score: float) -> str:
        size_gb = item['size'] / (1024 ** 3)
        name = os.path.basename(item['path'])
        parts = []
        if size_gb > 1.0:
            parts.append(f"unusually large ({size_gb:.1f} GB)")
        if item.get('age_days', 0) > 365:
            parts.append(f"extremely old ({int(item['age_days'])} days)")
        if item.get('depth', 0) > 8:
            parts.append(f"deeply nested (depth {item['depth']})")
        if not parts:
            parts.append("statistically unusual for its directory context")
        return f"'{name}' flagged as anomalous: {', '.join(parts)}."

    def _heuristic_fallback(self, file_list: list[dict]) -> list[dict]:
        """Simple rule-based fallback when sklearn is unavailable."""
        anomalies = []
        if not file_list:
            return anomalies
        for item in file_list:
            size_gb = item.get('size', 0) / (1024 ** 3)
            age = item.get('age_days', 0)
            if size_gb > 2.0 or (size_gb > 0.5 and age > 365):
                anomalies.append({
                    "path": item['path'],
                    "size": item['size'],
                    "anomaly_score": size_gb,
                    "reason": self._explain_anomaly(item, size_gb),
                    "risk": "High" if size_gb > 5 else "Medium",
                    "confidence": 70.0,
                })
        return anomalies


class OptimizationPlanner:
    """
    Aggregates insights from all sub-engines and ranks suggestions by impact vs risk.
    """

    def __init__(self):
        self.safety_classifier = FileSafetyClassifier()
        self.anomaly_detector = StorageAnomalyDetector()
        self.staleness_model = StoragePredictor()

    def generate_plan(self, scan_data: list[dict]) -> list[dict]:
        """
        Takes raw scan data and produces a ranked optimization plan.
        Each item: {'path': str, 'size': int, 'age_days': float, 'depth': int}
        Returns sorted list of suggestions.
        """
        if not scan_data:
            return []

        suggestions = []

        # 1. Classify safety
        paths = [item['path'] for item in scan_data if os.path.isfile(item.get('path', ''))]
        safety_results = self.safety_classifier.classify_batch(paths) if paths else []
        safety_map = {r['path']: r for r in safety_results}

        # 2. Detect anomalies
        anomalies = self.anomaly_detector.detect_anomalies(scan_data)
        anomaly_set = {a['path'] for a in anomalies}

        # 3. Merge & rank
        for item in scan_data:
            path = item.get('path', '')
            size_gb = item.get('size', 0) / (1024 ** 3)
            safety = safety_map.get(path, {"label": "Medium Risk", "confidence": 50.0, "risk_index": 2})

            # Impact = how much space we recover
            impact = min(10.0, size_gb * 2)

            # Risk = safety risk index (0=safe, 3=critical)
            risk = safety['risk_index']

            # Score = impact / (risk + 1) — higher is better
            score = impact / (risk + 1)

            # Boost if anomaly
            is_anomaly = path in anomaly_set
            if is_anomaly:
                score *= 1.5

            suggestions.append({
                "path": path,
                "size_gb": round(size_gb, 2),
                "safety": safety['label'],
                "safety_confidence": safety['confidence'],
                "is_anomaly": is_anomaly,
                "impact_score": round(score, 2),
                "action": self._recommend_action(safety['risk_index'], size_gb),
            })

        # Sort by impact_score descending
        suggestions.sort(key=lambda x: x['impact_score'], reverse=True)
        return suggestions

    def _recommend_action(self, risk_index: int, size_gb: float) -> str:
        if risk_index == 0:
            return "Safe to delete immediately"
        elif risk_index == 1:
            if size_gb > 1.0:
                return "Consider relocating to secondary drive"
            return "Review before deletion"
        elif risk_index == 2:
            return "Quarantine recommended – manual review"
        else:
            return "DO NOT TOUCH – Critical system file"
