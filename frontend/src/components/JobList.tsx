import { useEffect, useRef, useState } from 'react';
import { getJob } from '../api';
import type { Job } from '../types';
import { JobCard } from './JobCard';

interface Props {
  jobIds: string[];
}

export function JobList({ jobIds }: Props) {
  const [jobs, setJobs] = useState<Record<string, Job>>({});
  const jobsRef = useRef(jobs);

  // Keep ref in sync with state
  useEffect(() => {
    jobsRef.current = jobs;
  }, [jobs]);

  useEffect(() => {
    if (jobIds.length === 0) return;

    const poll = async () => {
      for (const id of jobIds) {
        const current = jobsRef.current[id];
        if (current && (current.status === 'done' || current.status === 'failed' || current.status === 'cancelled')) {
          continue;
        }
        try {
          const job = await getJob(id);
          setJobs(prev => ({ ...prev, [id]: job }));
        } catch {
          // Poll failures are transient, continue silently
        }
      }
    };

    poll();
    const timer = setInterval(poll, 3000);
    return () => clearInterval(timer);
  }, [jobIds]);

  const handleCancelled = (jobId: string) => {
    setJobs(prev => {
      const next = { ...prev };
      if (next[jobId]) next[jobId] = { ...next[jobId], status: 'cancelled' };
      return next;
    });
  };

  if (jobIds.length === 0) return null;

  return (
    <div className="space-y-3">
      {[...jobIds].reverse().map(id => {
        const job = jobs[id];
        if (!job) return (
          <div key={id} className="border border-gray-200 rounded-lg p-4 text-sm text-gray-400">
            Loading {id.slice(0, 8)}…
          </div>
        );
        return <JobCard key={id} job={job} onCancelled={handleCancelled} />;
      })}
    </div>
  );
}
