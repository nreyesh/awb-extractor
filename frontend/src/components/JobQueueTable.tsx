import React from 'react'
import {
  Download,
  AlertCircle,
  Clock,
  RotateCcw,
  Eye,
  CheckCircle2,
  XCircle,
  Loader2,
  FileCheck,
} from 'lucide-react'
import { apiClient } from '../api/client'
import { useAppStore } from '../stores/appStore'
import type { JobStatus, JobStage } from '../types/api'

interface JobQueueTableProps {
  onOpenReview?: (jobId: string) => void
  onInspect?: (jobId: string) => void
}

export const JobQueueTable: React.FC<JobQueueTableProps> = ({
  onOpenReview,
  onInspect,
}) => {
  const jobs = useAppStore((state) => state.jobs)
  const activeFilter = useAppStore((state) => state.activeFilter)
  const searchQuery = useAppStore((state) => state.searchQuery)
  const updateJobProgress = useAppStore((state) => state.updateJobProgress)

  const jobList = Object.values(jobs)
    .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
    .filter((job) => {
      if (activeFilter !== 'all' && job.status !== activeFilter) {
        return false
      }
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase()
        return job.filename.toLowerCase().includes(q) || job.job_id.toLowerCase().includes(q)
      }
      return true
    })

  const handleRetry = async (jobId: string) => {
    try {
      await apiClient.retryJob(jobId)
      const existing = jobs[jobId]
      if (existing) {
        updateJobProgress({
          job_id: jobId,
          filename: existing.filename,
          status: 'queued',
          stage: existing.current_stage,
          progress: existing.progress_percentage,
          message: 'Retrying from checkpoint...',
        })
      }
    } catch (err) {
      console.error('Failed to retry job:', err)
      alert(`Retry failed: ${err instanceof Error ? err.message : String(err)}`)
    }
  }

  const renderStatusBadge = (status: JobStatus) => {
    switch (status) {
      case 'queued':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700">
            <Clock className="w-3 h-3 text-slate-500" />
            Queued
          </span>
        )
      case 'processing':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-indigo-100 text-indigo-700">
            <Loader2 className="w-3 h-3 animate-spin text-indigo-600" />
            Processing
          </span>
        )
      case 'needs_review':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">
            <AlertCircle className="w-3 h-3 text-amber-600" />
            Needs Review
          </span>
        )
      case 'completed':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
            <CheckCircle2 className="w-3 h-3 text-emerald-600" />
            Completed
          </span>
        )
      case 'rejected':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-100 text-rose-800">
            <XCircle className="w-3 h-3 text-rose-600" />
            Rejected
          </span>
        )
      case 'failed':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-red-100 text-red-800">
            <AlertCircle className="w-3 h-3 text-red-600" />
            Failed
          </span>
        )
      default:
        return <span className="text-xs text-slate-500">{status}</span>
    }
  }

  const renderStageBadge = (stage: JobStage) => {
    return (
      <span className="px-2 py-0.5 rounded text-[11px] font-mono font-medium uppercase tracking-wider bg-slate-100 text-slate-600">
        {stage}
      </span>
    )
  }

  if (jobList.length === 0) {
    return (
      <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-12 text-center text-slate-500">
        <FileCheck className="w-10 h-10 mx-auto text-slate-300 mb-3" />
        <p className="font-medium text-slate-700">No documents found</p>
        <p className="text-xs text-slate-400 mt-1">
          {activeFilter !== 'all'
            ? `No documents with status "${activeFilter}" matching your search.`
            : 'Upload Air Waybill PDF or image files above to start extracting.'}
        </p>
      </div>
    )
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <tr>
              <th className="px-6 py-3.5">Document</th>
              <th className="px-6 py-3.5">Status</th>
              <th className="px-6 py-3.5">Stage</th>
              <th className="px-6 py-3.5">Progress</th>
              <th className="px-6 py-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {jobList.map((job) => (
              <tr key={job.job_id} className="hover:bg-slate-50/80 transition-colors">
                <td className="px-6 py-4">
                  <div className="font-semibold text-slate-800">{job.filename}</div>
                  <div className="text-xs text-slate-400 font-mono flex items-center gap-2 mt-0.5">
                    <span>{job.job_id.slice(0, 8)}...</span>
                    <span>•</span>
                    <span>{(job.file_size / 1024).toFixed(1)} KB</span>
                    {job.total_pages > 0 && (
                      <>
                        <span>•</span>
                        <span>{job.total_pages} {job.total_pages === 1 ? 'page' : 'pages'}</span>
                      </>
                    )}
                  </div>
                  {job.error_message && (
                    <div className="mt-1 text-xs text-rose-600 bg-rose-50 px-2 py-1 rounded inline-block">
                      {job.error_message}
                    </div>
                  )}
                </td>
                <td className="px-6 py-4">{renderStatusBadge(job.status)}</td>
                <td className="px-6 py-4">{renderStageBadge(job.current_stage)}</td>
                <td className="px-6 py-4">
                  <div className="w-32">
                    <div className="flex justify-between text-xs text-slate-500 font-medium mb-1">
                      <span>{job.progress_percentage}%</span>
                    </div>
                    <div className="w-full bg-slate-100 rounded-full h-1.5 overflow-hidden">
                      <div
                        className={`h-full transition-all duration-300 ${
                          job.status === 'completed'
                            ? 'bg-emerald-500'
                            : job.status === 'failed' || job.status === 'rejected'
                            ? 'bg-rose-500'
                            : job.status === 'needs_review'
                            ? 'bg-amber-500'
                            : 'bg-indigo-600'
                        }`}
                        style={{ width: `${Math.min(100, Math.max(0, job.progress_percentage))}%` }}
                      />
                    </div>
                  </div>
                </td>
                <td className="px-6 py-4 text-right space-x-2">
                  {job.status === 'needs_review' && (
                    <button
                      type="button"
                      onClick={() => onOpenReview?.(job.job_id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-amber-500 hover:bg-amber-600 text-white rounded-lg text-xs font-semibold transition-colors shadow-sm"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      Review
                    </button>
                  )}

                  {job.status === 'completed' && (
                    <>
                      <button
                        type="button"
                        onClick={() => onInspect?.(job.job_id)}
                        className="inline-flex items-center gap-1.5 px-2.5 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold transition-colors"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        Inspect
                      </button>
                      <a
                        href={`/api/jobs/${job.job_id}/download`}
                        download
                        className="inline-flex items-center gap-1.5 px-2.5 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-semibold transition-colors shadow-sm"
                      >
                        <Download className="w-3.5 h-3.5" />
                        JSON
                      </a>
                    </>
                  )}

                  {job.status === 'failed' && (
                    <button
                      type="button"
                      onClick={() => handleRetry(job.job_id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-xs font-semibold transition-colors shadow-sm"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      Retry from Checkpoint
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
