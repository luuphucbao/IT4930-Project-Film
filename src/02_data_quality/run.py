"""Run P02 from the repository root: python -m src.02_data_quality.run."""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path

os.environ.setdefault("DO_NOT_TRACK", "1")

from .runtime import RuntimeConfig, SourceSnapshot, RunPublication, code_provenance, load_completed_run


def execute(config: RuntimeConfig, run_id: str | None = None) -> Path:
    from .governance import MovieDataQualityGovernance
    from .features import CinematicFeatureStore
    from .drift import MovieDriftMonitor

    snapshot = SourceSnapshot(config)
    snapshot.verify()
    publication = RunPublication(config, run_id)
    logger = logging.getLogger("p02")
    logger.setLevel(logging.INFO)
    handler = logging.FileHandler(publication.path / "pipeline.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    try:
        logger.info("Source snapshot verified: %s, files=%s", snapshot.snapshot_id, len(snapshot.entries))
        with snapshot.connect() as connection:
            print("[1/4] Quality governance: full SQL + bounded Pandera", flush=True)
            quality = MovieDataQualityGovernance(connection, publication.path / "quality", sample_rows=config.sample_rows).run()
            quality["outputs"] = {key: "quality/" + value for key, value in quality["outputs"].items()}
            logger.info("Quality status=%s", quality["status"])
            if quality["status"] == "FAIL":
                raise ValueError("Quality gate FAIL: see quality/summary.json; no feature publication.")
            print("[2/4] Build movie-grain snapshot feature store", flush=True)
            features = CinematicFeatureStore(connection, publication.path, snapshot.snapshot_id, feature_version=config.feature_version).build()
            logger.info("Feature status=%s", features["status"])
            if features["status"] == "FAIL":
                raise ValueError("Feature gate FAIL; no completion marker.")
            print("[3/4] Compare release cohorts + Evidently report", flush=True)
            drift = MovieDriftMonitor(connection, publication.path, snapshot.snapshot_id, min_samples=config.drift_min_samples).run()
            logger.info("Drift status=%s (cohort comparison)", drift["status"])
        provenance = code_provenance(config.repo_root)
        logger.info("Preparing publication; all input bytes will be rechecked.")
        handler.close()
        logger.removeHandler(handler)
        print("[4/4] Reverify sources, publish and verify consumer manifest", flush=True)
        output = publication.publish(snapshot, {"quality": quality, "features": features, "drift": drift}, provenance)
        load_completed_run(output)
        print(json.dumps({"run": str(output), "quality": quality["status"], "features": features["status"], "drift": drift["status"], "source_files_unchanged": True}, ensure_ascii=False, indent=2), flush=True)
        return output
    except Exception as error:
        logger.error("Run failed: %s", error)
        handler.close()
        logger.removeHandler(handler)
        publication.fail(str(error))
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", help="New run ID; existing runs are never overwritten.")
    parser.add_argument("--sample-rows", type=int, default=2000)
    parser.add_argument("--memory-limit", default="2GB")
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    try:
        execute(RuntimeConfig(sample_rows=args.sample_rows, memory_limit=args.memory_limit, threads=args.threads), args.run_id)
    except (OSError, ValueError, RuntimeError) as error:
        print(f"P02 FAILED: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
