import { useState, useEffect } from 'react'
import { X, FileText, Download, CheckCircle2, AlertTriangle, Layers } from 'lucide-react'
import type { JobDetailResponse } from '../types/api'
import { apiClient } from '../api/client'

interface WaybillDetailModalProps {
  jobId: string | null
  onClose: () => void
}

export function WaybillDetailModal({ jobId, onClose }: WaybillDetailModalProps) {
  const [detail, setDetail] = useState<JobDetailResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!jobId) {
      setDetail(null)
      return
    }

    let isMounted = true
    setLoading(true)
    setError(null)

    apiClient
      .getJobDetail(jobId)
      .then((data) => {
        if (isMounted) {
          setDetail(data)
          setLoading(false)
        }
      })
      .catch((err) => {
        if (isMounted) {
          setError(err instanceof Error ? err.message : String(err))
          setLoading(false)
        }
      })

    return () => {
      isMounted = false
    }
  }, [jobId])

  if (!jobId) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-xs p-4 sm:p-6 animate-in fade-in duration-200">
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-4xl max-h-[90vh] flex flex-col border border-slate-200 overflow-hidden">
        {/* Modal Header */}
        <div className="px-6 py-4 bg-slate-900 text-white flex items-center justify-between border-b border-slate-800">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-indigo-500/20 text-indigo-300 rounded-lg">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                {detail?.filename || 'Document Details'}
              </h3>
              <p className="text-xs text-slate-400 font-mono">Job ID: {jobId}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-slate-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {loading ? (
            <div className="py-16 text-center text-slate-500 text-sm">
              Loading document metadata...
            </div>
          ) : error ? (
            <div className="py-12 text-center text-red-600 text-sm">{error}</div>
          ) : detail ? (
            <>
              {/* Summary Stats Grid */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase">Status</span>
                  <div className="text-sm font-bold text-slate-800 capitalize mt-0.5">
                    {detail.status}
                  </div>
                </div>
                <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase">Total Pages</span>
                  <div className="text-sm font-bold text-slate-800 mt-0.5">
                    {detail.total_pages}
                  </div>
                </div>
                <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase">AWB Pages</span>
                  <div className="text-sm font-bold text-indigo-600 mt-0.5">
                    {detail.awb_pages_count}
                  </div>
                </div>
                <div className="p-3 bg-slate-50 rounded-lg border border-slate-200">
                  <span className="text-[11px] font-semibold text-slate-500 uppercase">Waybills</span>
                  <div className="text-sm font-bold text-emerald-600 mt-0.5">
                    {detail.waybill_count}
                  </div>
                </div>
              </div>

              {/* Page Triage Classifications */}
              <div className="space-y-3">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <Layers className="w-3.5 h-3.5" /> Page Layout Triage Breakdown
                </h4>
                {detail.pages && detail.pages.length > 0 ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {detail.pages.map((p) => (
                      <div
                        key={p.page_number}
                        className="p-3 bg-white border border-slate-200 rounded-lg flex items-center justify-between text-xs shadow-2xs"
                      >
                        <div className="flex items-center gap-2.5">
                          <span className="font-semibold text-slate-700">Page {p.page_number}</span>
                          {p.is_awb ? (
                            <span className="px-2 py-0.5 text-[10px] font-semibold bg-indigo-100 text-indigo-700 rounded-full flex items-center gap-1">
                              <CheckCircle2 className="w-3 h-3 text-indigo-600" /> AWB Page
                            </span>
                          ) : (
                            <span className="px-2 py-0.5 text-[10px] font-semibold bg-slate-100 text-slate-600 rounded-full">
                              Non-AWB
                            </span>
                          )}
                        </div>
                        <span className="text-slate-500 text-[11px]">
                          {p.detected_sections_count} sections detected
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500 italic">
                    No individual page triage records recorded.
                  </p>
                )}
              </div>

              {/* Error Message Notice if any */}
              {detail.error_message && (
                <div className="p-3 bg-red-50 border border-red-200 rounded-lg flex items-start gap-2.5 text-xs text-red-800">
                  <AlertTriangle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-semibold">Execution Error:</span>
                    <p className="mt-0.5">{detail.error_message}</p>
                  </div>
                </div>
              )}
            </>
          ) : null}
        </div>

        {/* Modal Footer */}
        <div className="px-6 py-3.5 border-t border-slate-200 bg-slate-50 flex items-center justify-between">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 text-xs font-semibold text-slate-600 hover:text-slate-800 hover:bg-slate-200 rounded-lg transition-colors"
          >
            Close
          </button>
          {detail?.output_file_path && (
            <a
              href={`/api/jobs/${detail.job_id}/download`}
              download
              className="px-4 py-2 text-xs font-semibold bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg shadow-xs flex items-center gap-1.5 transition-colors"
            >
              <Download className="w-3.5 h-3.5" /> Download Consolidated JSON
            </a>
          )}
        </div>
      </div>
    </div>
  )
}
