import { create } from 'zustand'
import type {
  DocumentJobSummary,
  JobProgressEvent,
  JobStatus,
  SystemHealth,
} from '../types/api'

export interface AppStoreState {
  // Job Queue & History
  jobs: Record<string, DocumentJobSummary>;
  selectedJobId: string | null;
  activeFilter: JobStatus | 'all';
  searchQuery: string;

  // Real-Time Connection
  isSseConnected: boolean;

  // System Health
  health: SystemHealth | null;

  // Actions
  setJobs: (jobs: DocumentJobSummary[]) => void;
  updateJobProgress: (event: JobProgressEvent) => void;
  setSelectedJob: (jobId: string | null) => void;
  setFilter: (filter: JobStatus | 'all') => void;
  setSearchQuery: (query: string) => void;
  setHealth: (health: SystemHealth) => void;
  setSseStatus: (connected: boolean) => void;
}

export const useAppStore = create<AppStoreState>((set) => ({
  jobs: {},
  selectedJobId: null,
  activeFilter: 'all',
  searchQuery: '',
  isSseConnected: false,
  health: null,

  setJobs: (jobsList) =>
    set((state) => {
      const newJobs = { ...state.jobs }
      for (const job of jobsList) {
        newJobs[job.job_id] = job
      }
      return { jobs: newJobs }
    }),

  updateJobProgress: (event) =>
    set((state) => {
      const existing = state.jobs[event.job_id]
      const updated: DocumentJobSummary = {
        job_id: event.job_id,
        filename: event.filename,
        file_size: existing?.file_size || 0,
        status: event.status,
        current_stage: event.stage,
        progress_percentage: event.progress,
        total_pages: event.total_pages ?? existing?.total_pages ?? 0,
        awb_pages_count: event.awb_pages_count ?? existing?.awb_pages_count ?? 0,
        waybill_count: event.waybill_count ?? existing?.waybill_count ?? 0,
        output_file_path: event.output_file_path ?? existing?.output_file_path ?? null,
        error_message: event.error_message ?? existing?.error_message ?? null,
        created_at: existing?.created_at || new Date().toISOString(),
        updated_at: new Date().toISOString(),
      }
      return {
        jobs: {
          ...state.jobs,
          [event.job_id]: updated,
        },
      }
    }),

  setSelectedJob: (jobId) => set({ selectedJobId: jobId }),
  setFilter: (filter) => set({ activeFilter: filter }),
  setSearchQuery: (query) => set({ searchQuery: query }),
  setHealth: (health) => set({ health }),
  setSseStatus: (connected) => set({ isSseConnected: connected }),
}))
