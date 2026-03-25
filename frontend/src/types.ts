export type JobStatus = 'pending' | 'running' | 'done' | 'failed' | 'cancelled';

export interface JobResult {
  download_url: string;
  filename: string;
  metadata: Record<string, string>;
}

export interface Job {
  job_id: string;
  status: JobStatus;
  stage_detail: string | null;
  progress_pct: number;
  result: JobResult | null;
  error: string | null;
  failed_stage: string | null;
  created_at: string;
  updated_at: string;
}
