from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse

from backend.config import settings
from backend.job_store import job_store
from backend.models import JobResponse, JobResult, ProcessRequest
from backend.pipeline.orchestrator import run_pipeline

router = APIRouter()


@router.post("/process", status_code=202)
async def process(
    request: ProcessRequest,
    background_tasks: BackgroundTasks,
) -> dict:
    """Submit a YouTube URL for processing. Returns a job_id to poll."""
    job_id = job_store.create_job(
        params=request.model_dump(),
        source_type="youtube",
    )
    tmp_dir = Path(settings.TMP_DIR) / job_id
    tmp_dir.mkdir(parents=True, exist_ok=True)

    background_tasks.add_task(run_pipeline, job_id, request, "youtube")

    return {
        "job_id": job_id,
        "status": "pending",
        "poll_url": f"/api/jobs/{job_id}",
    }


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: str) -> JobResponse:
    """Poll a job's status."""
    job = job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    result = None
    if job.status == "done":
        result = JobResult(
            download_url=f"/api/jobs/{job_id}/download",
            filename=job.result_metadata.get("filename", "output.txt"),
            metadata=job.result_metadata,
        )

    return JobResponse(
        job_id=job.job_id,
        status=job.status,
        stage_detail=job.stage_detail,
        progress_pct=job.progress_pct,
        result=result,
        error=job.error,
        failed_stage=job.failed_stage,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("/jobs/{job_id}/download")
async def download_job(job_id: str) -> FileResponse:
    """Download the completed UltraStar .txt file."""
    job = job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "done":
        raise HTTPException(status_code=404, detail="Job not complete")
    if job.result_path is None or not job.result_path.exists():
        raise HTTPException(status_code=404, detail="Result file not found")

    filename = job.result_metadata.get("filename", "output.txt")
    return FileResponse(
        path=str(job.result_path),
        media_type="text/plain",
        filename=filename,
    )


@router.delete("/jobs/{job_id}", status_code=204)
async def delete_job(job_id: str) -> None:
    """Cancel a pending job and schedule cleanup."""
    job = job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    import asyncio
    import shutil

    job_store.update_status(job_id, "cancelled", "cancelled by client")
    tmp_dir = Path(settings.TMP_DIR) / job_id

    loop = asyncio.get_event_loop()
    loop.call_soon(lambda: shutil.rmtree(str(tmp_dir), ignore_errors=True))


@router.get("/health")
async def health() -> dict:
    """Health check endpoint."""
    return {"status": "ok", "version": "0.1.0"}
