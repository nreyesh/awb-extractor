# Frontend State & Component Contract

**Feature Branch**: `003-production-web-ui`  
**Language**: TypeScript 5.0+  
**Framework**: React 18+ (Vite, Tailwind CSS, Zustand)  

---

## 1. TypeScript Domain Models

```typescript
export type JobStatus = 
  | 'queued' 
  | 'processing' 
  | 'needs_review' 
  | 'completed' 
  | 'rejected' 
  | 'failed';

export type JobStage = 
  | 'upload' 
  | 'triage' 
  | 'cropping' 
  | 'extraction' 
  | 'validation' 
  | 'assembly' 
  | 'review' 
  | 'persistence' 
  | 'completed';

export interface DocumentJobSummary {
  job_id: string;
  filename: string;
  file_size: number;
  status: JobStatus;
  current_stage: JobStage;
  progress_percentage: number;
  total_pages: number;
  awb_pages_count: number;
  waybill_count: number;
  output_file_path?: string | null;
  error_message?: string | null;
  created_at: string;
  updated_at: string;
}

export interface PageClassification {
  page_number: number;
  is_awb: boolean;
  detected_sections_count: number;
  borderline_notice?: string | null;
  page_image_url: string;
}

export interface WaybillFields {
  airline_prefix: string;
  awb_number: string;
  shipper_name: string;
  shipper_address: string;
  shipper_city?: string | null;
  shipper_state_province?: string | null;
  shipper_postal_code?: string | null;
  shipper_country: string;
  consignee_name: string;
  consignee_address: string;
  consignee_city?: string | null;
  consignee_state_province?: string | null;
  consignee_postal_code?: string | null;
  consignee_country: string;
  issuing_agent_name?: string | null;
  issuing_agent_city?: string | null;
}

export interface MissingField {
  field_name: keyof WaybillFields;
  field_label: string;
  reason: string;
}

export interface ValidationIssue {
  field: string;
  message: string;
}

export interface ReviewSessionData {
  job_id: string;
  waybill_id: string;
  page_number: number;
  crop_image_url: string;
  page_image_url: string;
  fields: WaybillFields;
  missing_fields: MissingField[];
  validation_issues: ValidationIssue[];
}

export interface SystemHealth {
  web_server_status: 'healthy' | 'degraded';
  fastmcp_status: 'connected' | 'spawning' | 'disconnected';
  fastmcp_url: string;
  fastmcp_pid?: number | null;
  gemini_api_configured: boolean;
  output_dir_writable: boolean;
  active_workers: number;
  queued_jobs_count: number;
}
```

---

## 2. Zustand Store Interface (`useAppStore`)

```typescript
export interface AppStoreState {
  // Job Queue & History
  jobs: Record<string, DocumentJobSummary>;
  selectedJobId: string | null;
  activeFilter: JobStatus | 'all';
  
  // Real-Time Connection
  isSseConnected: boolean;
  
  // System Health
  health: SystemHealth | null;
  
  // Actions
  setJobs: (jobs: DocumentJobSummary[]) => void;
  updateJobProgress: (event: { job_id: string; stage: JobStage; progress: number; status?: JobStatus; message?: string }) => void;
  setSelectedJob: (jobId: string | null) => void;
  setFilter: (filter: JobStatus | 'all') => void;
  setHealth: (health: SystemHealth) => void;
  setSseStatus: (connected: boolean) => void;
}
```

---

## 3. UI Component Hierarchy & Contracts

```
[ AppShell ]
 ├── [ Header ]
 │    ├── Logo & App Title ("Air Waybill Extractor")
 │    └── [ SystemHealthBadge ] (Live indicator: FastMCP + Gemini status)
 │
 ├── [ DashboardView ] (Main View)
 │    ├── [ DropzoneUpload ] (Multi-file drag-and-drop, validates extensions)
 │    ├── [ FilterTabs ] (All / Processing / Needs Review / Completed / Rejected)
 │    └── [ JobQueueTable ]
 │         └── [ JobRow ] (Filename, Progress Bar, Status Badge, Action Buttons)
 │
 └── [ SplitReviewModal / ReviewView ] (Active when inspecting "needs_review")
      ├── [ HeaderBar ] (Document name, AWB ID, Page navigation)
      ├── [ LeftPane: DocumentViewport ]
      │    ├── Zoom / Pan Controls (Zoom In, Zoom Out, Reset, Fit)
      │    ├── Cropped Section Snippet (High-resolution focus area)
      │    └── Full Document Page Context
      └── [ RightPane: WaybillReviewForm ]
           ├── Header Info Fields (Prefix, Serial with live check-digit test)
           ├── Shipper Decomposed Address Fields
           ├── Consignee Decomposed Address Fields
           ├── Action Buttons: [ Reject Waybill ] [ Skip Field ] [ Approve & Finalize ]
```
