import { useState, useEffect } from 'react'
import { X, AlertCircle, Loader2 } from 'lucide-react'
import type { ReviewSessionData } from '../types/api'
import { apiClient } from '../api/client'
import { DocumentViewport } from './DocumentViewport'
import { WaybillReviewForm } from './WaybillReviewForm'

interface SplitReviewModalProps {
  jobId: string | null
  onClose: () => void
  onSuccess: () => void
}

export function SplitReviewModal({ jobId, onClose, onSuccess }: SplitReviewModalProps) {
  const [session, setSession] = useState<ReviewSessionData | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!jobId) {
      setSession(null)
      return
    }

    let isMounted = true
    setLoading(true)
    setError(null)

    apiClient
      .getReviewSession(jobId)
      .then((data) => {
        if (isMounted) {
          setSession(data)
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
      <div className="bg-white rounded-xl shadow-2xl w-full max-w-7xl h-[92vh] flex flex-col border border-slate-200 overflow-hidden">
        {/* Modal Header */}
        <div className="px-6 py-3.5 bg-slate-900 text-white flex items-center justify-between border-b border-slate-800">
          <div className="flex items-center gap-3">
            <span className="px-2 py-0.5 text-xs font-semibold bg-amber-500/20 text-amber-300 border border-amber-500/30 rounded-md uppercase tracking-wider">
              Operator Review Required
            </span>
            <span className="text-xs text-slate-300 font-mono">Job ID: {jobId}</span>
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
        <div className="flex-1 min-h-0 bg-slate-100 p-4">
          {loading ? (
            <div className="h-full flex flex-col items-center justify-center text-slate-500 gap-3">
              <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
              <p className="text-sm font-medium">Loading review session data...</p>
            </div>
          ) : error ? (
            <div className="h-full flex flex-col items-center justify-center text-slate-600 gap-3 max-w-md mx-auto text-center">
              <AlertCircle className="w-10 h-10 text-amber-500" />
              <h4 className="text-base font-bold text-slate-800">Review Session Unavailable</h4>
              <p className="text-xs text-slate-500">{error}</p>
              <button
                type="button"
                onClick={onClose}
                className="mt-2 px-4 py-2 bg-slate-800 text-white rounded-lg text-xs font-semibold hover:bg-slate-700"
              >
                Close Window
              </button>
            </div>
          ) : session ? (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 h-full">
              {/* Visual Split Left Pane: Document Viewport (7 cols) */}
              <div className="lg:col-span-7 h-full min-h-[300px]">
                <DocumentViewport
                  pageImageUrl={session.page_image_url}
                  cropImageUrl={session.crop_image_url}
                />
              </div>

              {/* Visual Split Right Pane: Editable Form (5 cols) */}
              <div className="lg:col-span-5 h-full min-h-[300px]">
                <WaybillReviewForm
                  jobId={jobId}
                  session={session}
                  onSubmitSuccess={() => {
                    onSuccess()
                    onClose()
                  }}
                  onCancel={onClose}
                />
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  )
}
