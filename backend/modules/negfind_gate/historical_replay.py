"""
Historical Replay
=================
Replay historical waves to output duplicate cluster list.
"""

import json
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from database.config import SessionLocal

from .dup_detector import DuplicateDetector, DuplicateCluster


class HistoricalReplay:
    """Replay historical waves to find duplicate clusters."""

    def __init__(self, db: Session = None):
        self.db = db or SessionLocal()
        self.detector = DuplicateDetector(threshold=0.72)

    def replay_waves(self, wave_count: int = 136) -> List[DuplicateCluster]:
        """Replay historical waves to find duplicate clusters."""
        from sqlalchemy import text

        # Load all missions from history
        query = text("""
            SELECT id, goal, repo, status, created_at
            FROM tensor_dev_missions
            ORDER BY created_at ASC
            LIMIT :limit
        """)
        missions = self.db.execute(query, {"limit": wave_count * 10}).mappings().all()

        # Index missions
        for mission in missions:
            goal = mission.get("goal", "")
            repo = mission.get("repo", "unknown")
            text_to_index = f"{repo}:{goal}"
            self.detector.add(f"mission:{mission['id']}", text_to_index)

        # Find clusters
        clusters = self.detector.find_clusters()
        return clusters

    def output_cluster_list(self, clusters: List[DuplicateCluster]) -> List[Dict[str, Any]]:
        """Output cluster list as JSON-serializable dict."""
        return [c.to_dict() for c in clusters]

    def close(self):
        """Close the database session."""
        self.db.close()
