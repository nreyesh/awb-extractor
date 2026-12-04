import { useEffect, useState } from 'react'
import { PlaneTakeoff, RefreshCw } from 'lucide-react'
import { apiClient } from './api/client'
import { DropzoneUpload } from './components/DropzoneUpload'
import { FilterTabs } from './components/FilterTabs'
import { JobQueueTable } from './components/JobQueueTable'
import { SplitReviewModal } from './components/SplitReviewModal'
import { SystemHealthBadge } from './components/SystemHealthBadge'
import { WaybillDetailModal } from './components/WaybillDetailModal'
import { useAppStore } from './stores/appStore'

export default function App() {
  const setJobs = useAppStore((state) => state.setJobs)
  const updateJobProgress = useAppStore((state) => state.updateJobProgress)
  const setSseStatus = useAppStore((state) => state.setSseStatus)
  const [activeReviewJobId, setActiveReviewJobId] = useState<string | null>(null)
  const [activeInspectJobId, setActiveInspectJobId] = useState<string | null>(null)
  const [isRefreshing, setIsRefreshing] = useState(false)

  // Initial load of jobs from local SQLite archive
  const loadJobs = async () => {
    setIsRefreshing(true)
    try {
      const res = await apiClient.getJobs('all', 100, 0)
      setJobs(res.jobs)
    } catch (err) {
      console.error('Failed to load jobs:', err)
    } finally {
      setIsRefreshing(false)
    }
  }

  useEffect(() => {
    loadJobs()

    // Establish persistent SSE connection for real-time stage progress
    const unsubscribe = apiClient.connectSse(
      (event) => {
        updateJobProgress(event)
      },
      (connected) => {
        setSseStatus(connected)
      }
    )

    return () => {
      unsubscribe()
    }
  }, [])

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col font-sans">
      {/* Navigation Header */}
      <header className="sticky top-0 z-40 bg-white border-b border-slate-200 px-6 py-3.5 shadow-xs">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-indigo-600 text-white rounded-xl shadow-xs">
              <PlaneTakeoff className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-slate-900 leading-tight">
                Air Waybill Extractor
              </h1>
              <p className="text-[11px] text-slate-500 font-medium">
                Local-First Logistics Intelligence Platform
              </p>
            </div>
          </div>

          <div className="flex items-center gap-4">
            <button
              type="button"
              onClick={loadJobs}
              disabled={isRefreshing}
              title="Refresh job list"
              className="p-1.5 text-slate-400 hover:text-slate-600 rounded-lg hover:bg-slate-100 transition-colors"
            >
              <RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />
            </button>
            <SystemHealthBadge />
          </div>
        </div>
      </header>

      {/* Main Dashboard Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-6 space-y-6">
        {/* Upload Dropzone */}
        <section>
          <DropzoneUpload />
        </section>

        {/* Filter Controls & Search */}
        <section className="pt-2">
          <FilterTabs />
        </section>

        {/* Live Extraction Queue & History Table */}
        <section>
          <JobQueueTable
            onOpenReview={(jobId) => setActiveReviewJobId(jobId)}
            onInspect={(jobId) => setActiveInspectJobId(jobId)}
          />
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white py-4 px-6 text-center text-xs text-slate-400">
        Air Waybill Extractor • Local Workstation Edition (Bound strictly to 127.0.0.1)
      </footer>

      {/* HITL Visual Split Review Modal */}
      <SplitReviewModal
        jobId={activeReviewJobId}
        onClose={() => setActiveReviewJobId(null)}
        onSuccess={() => {
          loadJobs()
        }}
      />

      {/* Historical Waybill Inspection Modal */}
      <WaybillDetailModal
        jobId={activeInspectJobId}
        onClose={() => setActiveInspectJobId(null)}
      />
    </div>
  )
}
