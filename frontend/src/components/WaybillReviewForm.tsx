import { useState, useEffect, useRef } from 'react'
import { AlertCircle, CheckCircle2, Check, X, Loader2 } from 'lucide-react'
import type { ReviewSessionData, WaybillFields } from '../types/api'
import { apiClient } from '../api/client'

interface WaybillReviewFormProps {
  jobId: string
  session: ReviewSessionData
  onSubmitSuccess: () => void
  onCancel: () => void
}

export function WaybillReviewForm({
  jobId,
  session,
  onSubmitSuccess,
  onCancel,
}: WaybillReviewFormProps) {
  const [fields, setFields] = useState<WaybillFields>({
    airline_prefix: session.fields?.airline_prefix || '',
    awb_number: session.fields?.awb_number || '',
    shipper_name: session.fields?.shipper_name || '',
    shipper_address: session.fields?.shipper_address || '',
    shipper_city: session.fields?.shipper_city || '',
    shipper_state_province: session.fields?.shipper_state_province || '',
    shipper_postal_code: session.fields?.shipper_postal_code || '',
    shipper_country: session.fields?.shipper_country || '',
    consignee_name: session.fields?.consignee_name || '',
    consignee_address: session.fields?.consignee_address || '',
    consignee_city: session.fields?.consignee_city || '',
    consignee_state_province: session.fields?.consignee_state_province || '',
    consignee_postal_code: session.fields?.consignee_postal_code || '',
    consignee_country: session.fields?.consignee_country || '',
    issuing_agent_name: session.fields?.issuing_agent_name || '',
    issuing_agent_city: session.fields?.issuing_agent_city || '',
  })

  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [isSubmitting, setIsSubmitting] = useState(false)
  const debounceTimers = useRef<Record<string, number>>({})

  // Initialize errors from session validation issues and missing fields
  useEffect(() => {
    const initialErrors: Record<string, string> = {}
    for (const issue of session.validation_issues || []) {
      initialErrors[issue.field] = issue.message
    }
    for (const missing of session.missing_fields || []) {
      if (!initialErrors[missing.field_name]) {
        initialErrors[missing.field_name] = missing.reason || 'Missing mandatory field'
      }
    }
    setFieldErrors(initialErrors)
  }, [session])

  const handleFieldChange = (fieldName: keyof WaybillFields, value: string) => {
    setFields((prev) => ({ ...prev, [fieldName]: value }))

    // Clear existing debounce timer for this field
    if (debounceTimers.current[fieldName]) {
      window.clearTimeout(debounceTimers.current[fieldName])
    }

    // Set 200ms debounced live validation
    debounceTimers.current[fieldName] = window.setTimeout(async () => {
      try {
        const res = await apiClient.validateField(jobId, fieldName, value)
        setFieldErrors((prev) => {
          const next = { ...prev }
          if (res.is_valid) {
            delete next[fieldName]
          } else {
            next[fieldName] = res.error_message || 'Validation failed'
          }
          return next
        })
      } catch (err) {
        console.error(`Validation error on field ${fieldName}:`, err)
      }
    }, 200)
  }

  const handleApprove = async () => {
    setIsSubmitting(true)
    try {
      await apiClient.submitReview(jobId, {
        injected_fields: fields,
        action: 'approve',
      })
      onSubmitSuccess()
    } catch (err) {
      alert(`Approval failed: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      setIsSubmitting(false)
    }
  }

  const handleReject = async () => {
    if (!confirm('Are you sure you want to mark this document as rejected?')) {
      return
    }
    setIsSubmitting(true)
    try {
      await apiClient.submitReview(jobId, {
        injected_fields: {},
        action: 'reject',
      })
      onSubmitSuccess()
    } catch (err) {
      alert(`Rejection failed: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      setIsSubmitting(false)
    }
  }

  const renderField = (
    fieldName: keyof WaybillFields,
    label: string,
    required = false,
    placeholder = ''
  ) => {
    const error = fieldErrors[fieldName]
    const value = fields[fieldName] || ''

    return (
      <div className="space-y-1">
        <div className="flex items-center justify-between text-xs">
          <label className="font-semibold text-slate-700 flex items-center gap-1">
            {label}
            {required && <span className="text-red-500">*</span>}
          </label>
          {error ? (
            <span className="text-[11px] text-amber-600 font-medium flex items-center gap-1">
              <AlertCircle className="w-3 h-3 text-amber-500" />
              {error}
            </span>
          ) : value ? (
            <span className="text-[11px] text-emerald-600 flex items-center gap-0.5">
              <CheckCircle2 className="w-3 h-3 text-emerald-500" /> Valid
            </span>
          ) : null}
        </div>
        <input
          type="text"
          value={value}
          onChange={(e) => handleFieldChange(fieldName, e.target.value)}
          placeholder={placeholder}
          className={`w-full px-3 py-1.5 text-xs rounded-md border transition-colors outline-hidden ${
            error
              ? 'border-amber-400 bg-amber-50/50 focus:border-amber-500 focus:ring-1 focus:ring-amber-400'
              : 'border-slate-300 bg-white focus:border-indigo-500 focus:ring-1 focus:ring-indigo-400 text-slate-800'
          }`}
        />
      </div>
    )
  }

  return (
    <div className="flex flex-col h-full bg-white rounded-lg border border-slate-200 shadow-xs">
      <div className="px-5 py-3 border-b border-slate-200 bg-slate-50/70 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-slate-900">Waybill Verification</h3>
          <p className="text-xs text-slate-500">
            Page {session.page_number} • Live validation active
          </p>
        </div>
        {Object.keys(fieldErrors).length > 0 ? (
          <span className="px-2 py-0.5 text-xs font-semibold bg-amber-100 text-amber-800 rounded-full flex items-center gap-1">
            <AlertCircle className="w-3.5 h-3.5 text-amber-600" />
            {Object.keys(fieldErrors).length} issues
          </span>
        ) : (
          <span className="px-2 py-0.5 text-xs font-semibold bg-emerald-100 text-emerald-800 rounded-full flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
            All fields valid
          </span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-5">
        {/* Serial Number & Prefix */}
        <div className="grid grid-cols-3 gap-3">
          <div className="col-span-1">
            {renderField('airline_prefix', 'Airline Prefix', true, '020')}
          </div>
          <div className="col-span-2">
            {renderField('awb_number', 'AWB Serial Number', true, '12345675')}
          </div>
        </div>

        {/* Shipper Details */}
        <div className="space-y-3 pt-2 border-t border-slate-100">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
            Shipper Information
          </h4>
          {renderField('shipper_name', 'Shipper Name', true, 'Full company or person name')}
          {renderField('shipper_address', 'Shipper Street Address', true, 'Street, building, suite only')}
          <div className="grid grid-cols-2 gap-3">
            {renderField('shipper_city', 'City', false, 'City')}
            {renderField('shipper_country', 'Country', true, 'US, DE, etc.')}
          </div>
        </div>

        {/* Consignee Details */}
        <div className="space-y-3 pt-2 border-t border-slate-100">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
            Consignee Information
          </h4>
          {renderField('consignee_name', 'Consignee Name', true, 'Full company or person name')}
          {renderField('consignee_address', 'Consignee Street Address', true, 'Street, building, suite only')}
          <div className="grid grid-cols-2 gap-3">
            {renderField('consignee_city', 'City', false, 'City')}
            {renderField('consignee_country', 'Country', true, 'US, DE, etc.')}
          </div>
        </div>

        {/* Carrier Agent Details */}
        <div className="space-y-3 pt-2 border-t border-slate-100">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
            Carrier Agent Details
          </h4>
          <div className="grid grid-cols-2 gap-3">
            {renderField('issuing_agent_name', 'Agent Name', false, 'Cargo agent name')}
            {renderField('issuing_agent_city', 'Agent City', false, 'City')}
          </div>
        </div>
      </div>

      {/* Action Footer */}
      <div className="px-5 py-3 border-t border-slate-200 bg-slate-50 flex items-center justify-between">
        <button
          type="button"
          onClick={handleReject}
          disabled={isSubmitting}
          className="px-3 py-1.5 text-xs font-medium text-red-600 hover:text-red-700 hover:bg-red-50 rounded-lg transition-colors flex items-center gap-1.5"
        >
          <X className="w-3.5 h-3.5" /> Reject Job
        </button>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onCancel}
            disabled={isSubmitting}
            className="px-3.5 py-1.5 text-xs font-medium text-slate-600 hover:text-slate-800 hover:bg-slate-200/60 rounded-lg transition-colors"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleApprove}
            disabled={isSubmitting || Object.keys(fieldErrors).length > 0}
            className={`px-4 py-1.5 text-xs font-semibold rounded-lg shadow-xs flex items-center gap-1.5 transition-all ${
              Object.keys(fieldErrors).length > 0
                ? 'bg-slate-200 text-slate-400 cursor-not-allowed'
                : 'bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer'
            }`}
          >
            {isSubmitting ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Check className="w-3.5 h-3.5" />
            )}
            Approve & Save
          </button>
        </div>
      </div>
    </div>
  )
}
