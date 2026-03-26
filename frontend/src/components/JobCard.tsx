import type { Job } from '../types';
import { deleteJob } from '../api';

interface Props {
  job: Job;
  onCancelled: (jobId: string) => void;
}

const STATUS_COLORS: Record<string, string> = {
  pending: 'bg-yellow-100 text-yellow-800',
  running: 'bg-blue-100 text-blue-800',
  done: 'bg-green-100 text-green-800',
  failed: 'bg-red-100 text-red-800',
  cancelled: 'bg-gray-100 text-gray-600',
};

export function JobCard({ job, onCancelled }: Props) {
  const BASE_URL = (import.meta.env.VITE_API_URL ?? '') + '/api';

  const handleCancel = async () => {
    try {
      await deleteJob(job.job_id);
      onCancelled(job.job_id);
    } catch {
      // Cancel request failed silently — UI will show stale status until next poll
    }
  };

  return (
    <div className="border border-gray-200 rounded-lg p-4 bg-white shadow-sm">
      <div className="flex items-center justify-between mb-2">
        <span className="font-mono text-xs text-gray-400">{job.job_id.slice(0, 8)}…</span>
        <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${STATUS_COLORS[job.status] ?? 'bg-gray-100'}`}>
          {job.status}
        </span>
      </div>

      {job.stage_detail && (
        <p className="text-sm text-gray-600 mb-2">{job.stage_detail}</p>
      )}

      {(job.status === 'running' || job.status === 'pending') && (
        <div className="w-full bg-gray-200 rounded-full h-2 mb-2">
          <div
            className="bg-blue-500 h-2 rounded-full transition-all duration-300"
            style={{ width: `${job.progress_pct ?? 0}%` }}
          />
        </div>
      )}

      {job.status === 'done' && job.result && (
        <div className="mt-3 space-y-2">
          <a
            href={`${BASE_URL}/jobs/${job.job_id}/download-zip`}
            download
            className="inline-block bg-green-600 text-white text-sm font-medium px-4 py-2 rounded hover:bg-green-700"
          >
            Download ZIP
          </a>
          {job.result.metadata?.title && (
            <p className="text-sm text-gray-700 font-medium">{job.result.metadata.title}</p>
          )}
          {job.result.metadata?.artist && (
            <p className="text-xs text-gray-500">{job.result.metadata.artist}</p>
          )}
        </div>
      )}

      {job.status === 'failed' && job.error && (
        <p className="text-sm text-red-500 mt-1">Error: {job.error}</p>
      )}

      {(job.status === 'pending' || job.status === 'running') && (
        <button
          onClick={handleCancel}
          className="mt-2 text-xs text-gray-500 hover:text-red-500"
        >
          Cancel
        </button>
      )}
    </div>
  );
}
