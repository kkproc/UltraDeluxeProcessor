"""Thread-safe job store for managing processing jobs."""

import dataclasses
import threading
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path


@dataclass
class JobRecord:
    """Internal record of a processing job."""

    job_id: str
    status: str  # pending | running | done | failed
    stage_detail: str | None = None
    progress_pct: int = 0
    source_type: str = "youtube"  # "youtube" | "upload"
    params: dict = field(default_factory=dict)
    tmp_dir: Path | None = None
    result_path: Path | None = None
    result_metadata: dict = field(default_factory=dict)
    error: str | None = None
    failed_stage: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class JobStore:
    """Thread-safe singleton for managing all active/completed jobs."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._lock = threading.Lock()

    def create_job(self, params: dict, source_type: str) -> str:
        """Creates a new job, returns job_id."""
        job_id = str(uuid.uuid4())
        with self._lock:
            self._jobs[job_id] = JobRecord(
                job_id=job_id,
                status="pending",
                source_type=source_type,
                params=dict(params),
            )
        return job_id

    def get_job(self, job_id: str) -> JobRecord | None:
        """Retrieve a job by ID (thread-safe)."""
        with self._lock:
            job = self._jobs.get(job_id)
            return dataclasses.replace(job) if job is not None else None

    def update_status(
        self,
        job_id: str,
        status: str,
        detail: str | None = None,
        progress_pct: int | None = None,
    ) -> None:
        """Update job status and optional progress."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.status = status
                if detail is not None:
                    job.stage_detail = detail
                if progress_pct is not None:
                    job.progress_pct = progress_pct
                job.updated_at = datetime.now(UTC)

    def set_result(
        self, job_id: str, result_path: Path, metadata: dict
    ) -> None:
        """Mark job as done with result file and metadata."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.result_path = result_path
                job.result_metadata = metadata
                job.status = "done"
                job.progress_pct = 100
                job.updated_at = datetime.now(UTC)

    def set_failed(self, job_id: str, error: str, stage: str) -> None:
        """Mark job as failed with error message and stage."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.status = "failed"
                job.error = error
                job.failed_stage = stage
                job.updated_at = datetime.now(UTC)


# Module-level singleton instance
job_store = JobStore()
