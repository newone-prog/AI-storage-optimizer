import os
from utils.logger import get_logger

logger = get_logger("DevAnalyzer")


class DevEnvironmentAnalyzer:
    """Detects heavy developer workspaces and redundant environments."""

    def __init__(self):
        self.target_envs = {
            "node_modules": "Node.js Dependencies",
            "venv": "Python Virtual Environment",
            "env": "Python Virtual Environment",
            ".venv": "Python Virtual Environment",
            ".conda": "Conda Environment",
            ".tox": "Tox Test Environment",
        }

    def scan_environments(self, search_paths: list) -> list:
        logger.info("Scanning for developer environments...")
        dev_envs = []

        for root_dir in search_paths:
            if not os.path.exists(root_dir):
                continue

            for root, dirs, _ in os.walk(root_dir):
                # We don't want to get stuck deep inside a node_modules folder trying to find more node_modules
                # So we modify dirs in-place to prune the search tree when we hit a target
                dirs_to_remove = []
                for d in dirs:
                    if d in self.target_envs:
                        env_path = os.path.join(root, d)
                        try:
                            # Calculate size (this can be slow, but we'll do a quick estimate or just full sum)
                            size = self._get_dir_size(env_path)
                            if size > 50 * 1024 * 1024:  # Only flag if > 50 MB
                                dev_envs.append(
                                    {
                                        "path": env_path,
                                        "type": self.target_envs[d],
                                        "size": size,
                                        "parent_project": os.path.basename(root),
                                    }
                                )
                            dirs_to_remove.append(
                                d
                            )  # Prune recursion into this environment folder
                        except Exception as e:
                            logger.debug(
                                f"Access denied parsing dev env {env_path}: {e}"
                            )

                for d in dirs_to_remove:
                    dirs.remove(d)

        return dev_envs

    def _get_dir_size(self, path: str) -> int:
        total = 0
        for dirpath, _, filenames in os.walk(path):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                if not os.path.islink(fp):
                    try:
                        total += os.path.getsize(fp)
                    except:
                        pass
        return total

    def generate_recommendations(self, dev_envs: list) -> list:
        recs = []
        if not dev_envs:
            return recs

        node_count = sum(1 for e in dev_envs if "Node.js" in e["type"])
        py_count = sum(1 for e in dev_envs if "Python" in e["type"])
        total_dev_size = sum(e["size"] for e in dev_envs)

        if total_dev_size > 1 * (1024**3):
            recs.append(
                {
                    "type": "Heavy Developer Workspaces",
                    "risk": "Medium",
                    "confidence": 98.5,
                    "message": f"Found {len(dev_envs)} isolated developer environments (venv/node_modules) consuming {(total_dev_size / (1024**3)):.1f} GB. Recommendation: Consider migrating Node to PNPM to globally symlink node_modules, or relocate heavy projects to a dedicated drive.",
                }
            )
        elif len(dev_envs) > 0:
            recs.append(
                {
                    "type": "Developer Environments Detected",
                    "risk": "Low",
                    "confidence": 85.0,
                    "message": f"Found {len(dev_envs)} developer environments totaling {(total_dev_size / (1024**3)):.2f} GB. These are safe to clean if their parent projects are no longer active.",
                }
            )

        if node_count > 3:
            recs.append(
                {
                    "type": "Node Module Proliferation",
                    "risk": "Low",
                    "confidence": 99.0,
                    "message": f"Detected {node_count} instances of `node_modules`. Web development projects often sit inactive. Deleting older isolated dependencies can safely yield significant space.",
                }
            )

        return recs
