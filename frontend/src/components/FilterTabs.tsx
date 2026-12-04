import React from 'react'
import { Search } from 'lucide-react'
import { useAppStore } from '../stores/appStore'
import type { JobStatus } from '../types/api'

export const FilterTabs: React.FC = () => {
  const jobs = useAppStore((state) => state.jobs)
  const activeFilter = useAppStore((state) => state.activeFilter)
  const setFilter = useAppStore((state) => state.setFilter)
  const searchQuery = useAppStore((state) => state.searchQuery)
  const setSearchQuery = useAppStore((state) => state.setSearchQuery)

  const jobList = Object.values(jobs)
  const counts = {
    all: jobList.length,
    processing: jobList.filter((j) => j.status === 'processing' || j.status === 'queued').length,
    needs_review: jobList.filter((j) => j.status === 'needs_review').length,
    completed: jobList.filter((j) => j.status === 'completed').length,
    rejected: jobList.filter((j) => j.status === 'rejected').length,
    failed: jobList.filter((j) => j.status === 'failed').length,
  }

  const tabs: { id: JobStatus | 'all'; label: string; count: number }[] = [
    { id: 'all', label: 'All Documents', count: counts.all },
    { id: 'processing', label: 'In Progress', count: counts.processing },
    { id: 'needs_review', label: 'Needs Review', count: counts.needs_review },
    { id: 'completed', label: 'Completed', count: counts.completed },
    { id: 'rejected', label: 'Rejected', count: counts.rejected },
    { id: 'failed', label: 'Failed', count: counts.failed },
  ]

  return (
    <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
      {/* Filter Tabs */}
      <div className="flex items-center gap-1.5 overflow-x-auto w-full sm:w-auto p-1 bg-slate-100 rounded-lg">
        {tabs.map((tab) => {
          const isActive = activeFilter === tab.id
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setFilter(tab.id)}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold whitespace-nowrap transition-colors flex items-center gap-1.5 ${
                isActive
                  ? 'bg-white text-slate-800 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <span>{tab.label}</span>
              <span
                className={`px-1.5 py-0.2 rounded-full text-[10px] ${
                  isActive ? 'bg-indigo-100 text-indigo-700' : 'bg-slate-200 text-slate-600'
                }`}
              >
                {tab.count}
              </span>
            </button>
          )
        })}
      </div>

      {/* Search Bar */}
      <div className="relative w-full sm:w-64">
        <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search documents or AWB..."
          className="w-full pl-9 pr-3 py-1.5 text-xs bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 text-slate-800 placeholder-slate-400 shadow-sm"
        />
      </div>
    </div>
  )
}
