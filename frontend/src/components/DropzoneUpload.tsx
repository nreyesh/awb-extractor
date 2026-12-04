import React, { useRef, useState } from 'react'
import { UploadCloud, FileText, AlertCircle, X } from 'lucide-react'
import { apiClient } from '../api/client'
import { useAppStore } from '../stores/appStore'

const ALLOWED_EXTENSIONS = ['.pdf', '.png', '.jpg', '.jpeg', '.tiff', '.tif']
const MAX_FILE_SIZE = 50 * 1024 * 1024 // 50MB

export const DropzoneUpload: React.FC = () => {
  const [isDragging, setIsDragging] = useState(false)
  const [selectedFiles, setSelectedFiles] = useState<File[]>([])
  const [isUploading, setIsUploading] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const setJobs = useAppStore((state) => state.setJobs)

  const validateFiles = (files: FileList | File[]): File[] => {
    const valid: File[] = []
    let error: string | null = null

    for (let i = 0; i < files.length; i++) {
      const file = files[i]
      const ext = '.' + file.name.split('.').pop()?.toLowerCase()

      if (!ALLOWED_EXTENSIONS.includes(ext)) {
        error = `File "${file.name}" has an unsupported format. Supported: PDF, PNG, JPG, TIFF.`
        break
      }

      if (file.size > MAX_FILE_SIZE) {
        error = `File "${file.name}" exceeds the 50MB limit.`
        break
      }

      valid.push(file)
    }

    if (error) {
      setErrorMessage(error)
      return []
    }

    setErrorMessage(null)
    return valid
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(true)
  }

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const valid = validateFiles(e.dataTransfer.files)
      if (valid.length > 0) {
        setSelectedFiles((prev) => [...prev, ...valid])
      }
    }
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      const valid = validateFiles(e.target.files)
      if (valid.length > 0) {
        setSelectedFiles((prev) => [...prev, ...valid])
      }
    }
  }

  const removeFile = (index: number) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index))
  }

  const handleUpload = async () => {
    if (selectedFiles.length === 0) return

    setIsUploading(true)
    setErrorMessage(null)

    try {
      const jobs = await apiClient.uploadDocuments(selectedFiles)
      setJobs(jobs)
      setSelectedFiles([])
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Upload failed'
      setErrorMessage(msg)
    } finally {
      setIsUploading(false)
    }
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-200 p-6">
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
          isDragging
            ? 'border-indigo-500 bg-indigo-50/50'
            : 'border-slate-300 hover:border-slate-400 bg-slate-50/50'
        }`}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.png,.jpg,.jpeg,.tiff,.tif"
          onChange={handleFileChange}
          className="hidden"
        />
        <div className="flex flex-col items-center justify-center space-y-3">
          <div className="p-3 bg-indigo-100 text-indigo-600 rounded-full">
            <UploadCloud className="w-8 h-8" />
          </div>
          <div>
            <p className="text-base font-semibold text-slate-800">
              Drop Air Waybill files here, or <span className="text-indigo-600">browse</span>
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Supports multi-page PDF, PNG, JPG, TIFF up to 50MB each
            </p>
          </div>
        </div>
      </div>

      {errorMessage && (
        <div className="mt-4 p-3 bg-rose-50 border border-rose-200 rounded-lg flex items-center gap-2 text-rose-700 text-sm">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {selectedFiles.length > 0 && (
        <div className="mt-4">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
            Selected Files ({selectedFiles.length})
          </h4>
          <div className="space-y-2 max-h-48 overflow-y-auto">
            {selectedFiles.map((file, idx) => (
              <div
                key={`${file.name}-${idx}`}
                className="flex items-center justify-between p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-sm"
              >
                <div className="flex items-center gap-2.5 overflow-hidden">
                  <FileText className="w-4 h-4 text-slate-500 shrink-0" />
                  <span className="truncate text-slate-700 font-medium">{file.name}</span>
                  <span className="text-xs text-slate-400 shrink-0">
                    ({(file.size / 1024).toFixed(1)} KB)
                  </span>
                </div>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation()
                    removeFile(idx)
                  }}
                  className="text-slate-400 hover:text-slate-600 p-1"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>

          <div className="mt-4 flex justify-end">
            <button
              type="button"
              disabled={isUploading}
              onClick={handleUpload}
              className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 disabled:bg-indigo-400 text-white font-medium rounded-lg text-sm transition-colors shadow-sm"
            >
              {isUploading ? 'Uploading & Enqueuing...' : `Upload & Extract (${selectedFiles.length})`}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
