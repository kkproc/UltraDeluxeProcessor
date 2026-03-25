import { useState } from 'react';
import { SubmitForm } from './components/SubmitForm';
import { JobList } from './components/JobList';

export default function App() {
  const [jobIds, setJobIds] = useState<string[]>([]);

  const handleJobCreated = (jobId: string) => {
    setJobIds(prev => [...prev, jobId]);
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200 px-6 py-4">
        <h1 className="text-xl font-bold text-gray-900">UltraStar Processor</h1>
        <p className="text-sm text-gray-500">Convert YouTube videos to UltraStar Deluxe karaoke files</p>
      </header>
      <main className="max-w-2xl mx-auto px-6 py-8">
        <SubmitForm onJobCreated={handleJobCreated} />
        <JobList jobIds={jobIds} />
      </main>
    </div>
  );
}
