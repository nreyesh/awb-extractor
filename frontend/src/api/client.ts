import type {
  DocumentJobSummary,
  FieldValidationResponse,
  JobDetailResponse,
  JobProgressEvent,
  JobsListResponse,
  ReviewSessionData,
  ReviewSubmissionRequest,
  SystemHealth,
} from '../types/api'

const API_BASE = '/api'

export const apiClient = {
  /** Uploads one or more documents to initiate transcription */
  async uploadDocuments(files: File[]): Promise<DocumentJobSummary[]> {
    const formData = new FormData()
    for (const file of files) {
      formData.append('files', file)
    }

    const response = await fetch(`${API_BASE}/documents/upload`, {
      method: 'POST',
      body: formData,
    })

    if (!response.ok) {
      const err = await response.text()
      throw new Error(`Upload failed (${response.status}): ${err}`)
    }

    return response.json()
  },

  /** Retrieves a paginated list of jobs with optional status filter */
  async getJobs(status?: string, limit = 50, offset = 0): Promise<JobsListResponse> {
    const params = new URLSearchParams()
    if (status && status !== 'all') {
      params.append('status', status)
    }
    params.append('limit', String(limit))
    params.append('offset', String(offset))

    const response = await fetch(`${API_BASE}/jobs?${params.toString()}`)
    if (!response.ok) {
      throw new Error(`Failed to fetch jobs: ${response.statusText}`)
    }
    return response.json()
  },

  /** Retrieves detailed job metadata and page classifications */
  async getJobDetail(jobId: string): Promise<JobDetailResponse> {
    const response = await fetch(`${API_BASE}/jobs/${encodeURIComponent(jobId)}`)
    if (!response.ok) {
      throw new Error(`Failed to fetch job detail for ${jobId}`)
    }
    return response.json()
  },

  /** Retrieves active review session data for HITL inspection */
  async getReviewSession(jobId: string): Promise<ReviewSessionData> {
    const response = await fetch(`${API_BASE}/jobs/${encodeURIComponent(jobId)}/review`)
    if (!response.ok) {
      throw new Error(`Failed to fetch review session for ${jobId}`)
    }
    return response.json()
  },

  /** Validates a single field against FastMCP IATA rules in real time */
  async validateField(
    jobId: string,
    fieldName: string,
    value: string
  ): Promise<FieldValidationResponse> {
    const response = await fetch(
      `${API_BASE}/jobs/${encodeURIComponent(jobId)}/validate-field`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ field_name: fieldName, value }),
      }
    )
    if (!response.ok) {
      throw new Error(`Field validation failed: ${response.statusText}`)
    }
    return response.json()
  },

  /** Submits operator review corrections and approval */
  async submitReview(
    jobId: string,
    payload: ReviewSubmissionRequest
  ): Promise<{ success: boolean; job_id: string }> {
    const response = await fetch(
      `${API_BASE}/jobs/${encodeURIComponent(jobId)}/review`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      }
    )
    if (!response.ok) {
      throw new Error(`Review submission failed: ${response.statusText}`)
    }
    return response.json()
  },

  /** Triggers checkpoint retry for an interrupted or failed job */
  async retryJob(jobId: string): Promise<{ job_id: string; status: string }> {
    const response = await fetch(
      `${API_BASE}/jobs/${encodeURIComponent(jobId)}/retry`,
      { method: 'POST' }
    )
    if (!response.ok) {
      throw new Error(`Retry failed for job ${jobId}`)
    }
    return response.json()
  },

  /** Fetches system diagnostic readiness and microservice health */
  async getHealth(): Promise<SystemHealth> {
    const response = await fetch(`${API_BASE}/health`)
    if (!response.ok) {
      throw new Error(`Health check failed: ${response.statusText}`)
    }
    return response.json()
  },

  /** Establishes persistent SSE event connection for live updates */
  connectSse(
    onProgress: (event: JobProgressEvent) => void,
    onStatusChange?: (connected: boolean) => void
  ): () => void {
    let eventSource: EventSource | null = new EventSource(`${API_BASE}/jobs/stream`)

    eventSource.onopen = () => {
      onStatusChange?.(true)
    }

    eventSource.addEventListener('connected', () => {
      onStatusChange?.(true)
    })

    eventSource.addEventListener('job_progress', (e: MessageEvent) => {
      try {
        const data: JobProgressEvent = JSON.parse(e.data)
        onProgress(data)
      } catch (err) {
        console.error('Failed to parse SSE job_progress event:', err)
      }
    })

    eventSource.onerror = () => {
      onStatusChange?.(false)
    }

    // Return cleanup unsubscribe callback
    return () => {
      if (eventSource) {
        eventSource.close()
        eventSource = null
        onStatusChange?.(false)
      }
    }
  },
}
