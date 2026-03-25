const BASE_URL = (import.meta.env.VITE_API_URL ?? '') + '/api';

export async function submitJob(youtube_url: string): Promise<{ job_id: string }> {
  const res = await fetch(`${BASE_URL}/process`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ youtube_url }),
  });
  if (!res.ok) throw new Error(`Submit failed: ${res.statusText}`);
  return res.json();
}

export async function getJob(job_id: string): Promise<import('./types').Job> {
  const res = await fetch(`${BASE_URL}/jobs/${job_id}`);
  if (!res.ok) throw new Error(`Poll failed: ${res.statusText}`);
  return res.json();
}

export async function deleteJob(job_id: string): Promise<void> {
  const res = await fetch(`${BASE_URL}/jobs/${job_id}`, { method: 'DELETE' });
  if (!res.ok && res.status !== 204) throw new Error(`Cancel failed: ${res.statusText}`);
}
