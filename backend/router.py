import asyncio
import shutil
import tempfile
import zipfile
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
    # Create tmp_dir here so the orchestrator can write into it immediately.
    # Convention: upload endpoint would also save the source file here before
    # calling run_pipeline.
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


@router.get("/jobs/{job_id}/download-zip")
async def download_zip(job_id: str) -> FileResponse:
    """Download all UltraStar output files as a ZIP archive."""
    job = job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "done":
        raise HTTPException(status_code=404, detail="Job not complete")
    folder_str = job.result_metadata.get("output_folder")
    if not folder_str:
        raise HTTPException(status_code=404, detail="Output folder not available")
    output_folder = Path(folder_str)
    if not output_folder.exists():
        raise HTTPException(status_code=404, detail="Output folder not found on disk")

    folder_name = output_folder.name
    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    tmp.close()
    with zipfile.ZipFile(tmp.name, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(output_folder.iterdir()):
            zf.write(f, arcname=f"{folder_name}/{f.name}")

    return FileResponse(
        path=tmp.name,
        media_type="application/zip",
        filename=f"{folder_name}.zip",
        background=BackgroundTasks(),
    )


@router.get("/jobs/{job_id}/output-folder")
async def get_output_folder(job_id: str) -> dict:
    """Return the output folder path for a completed job."""
    job = job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != "done":
        raise HTTPException(status_code=404, detail="Job not complete")
    folder = job.result_metadata.get("output_folder")
    return {"output_folder": str(folder) if folder else None}


@router.delete("/jobs/{job_id}", status_code=204)
async def delete_job(job_id: str, background_tasks: BackgroundTasks) -> None:
    """Cancel a job and schedule cleanup.

    Note: if the pipeline is already running, it will complete before the
    job_store status is overwritten — cooperative cancellation is not yet
    implemented for in-flight jobs.
    """
    job = job_store.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    job_store.update_status(job_id, "cancelled", "cancelled by client")
    tmp_dir = Path(settings.TMP_DIR) / job_id

    # Use BackgroundTasks so the blocking rmtree runs off the event loop thread.
    background_tasks.add_task(shutil.rmtree, str(tmp_dir), True)


@router.get("/health")
async def health() -> dict:
    """Health check endpoint."""
    return {"status": "ok", "version": "0.1.0"}
