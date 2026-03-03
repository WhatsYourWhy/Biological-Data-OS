from __future__ import annotations

import argparse
import json

from app.db import SessionLocal
from app.persistence.repositories.semantic_artifact_repository import SemanticArtifactRepository
from app.services.semantic_artifact_service import SemanticArtifactService


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate and persist semantic ontology diff reports")
    parser.add_argument("--artifact-name", required=True)
    parser.add_argument("--base-version", required=True)
    parser.add_argument("--target-version", required=True)
    args = parser.parse_args()

    with SessionLocal() as session:
        service = SemanticArtifactService(SemanticArtifactRepository(session))
        report = service.generate_ontology_diff(
            artifact_name=args.artifact_name,
            base_version=args.base_version,
            target_version=args.target_version,
        )
        session.commit()

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

