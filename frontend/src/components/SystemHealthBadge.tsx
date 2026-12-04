import React, { useEffect, useState } from 'react'
import { Activity, CheckCircle2, AlertTriangle, XCircle, RefreshCw } from 'lucide-react'
import { apiClient } from '../api/client'
import { useAppStore } from '../stores/appStore'

export const SystemHealthBadge: React.FC = () => {
  const health = useAppStore((state) => state.health)
  const setHealth = useAppStore((state) => state.setHealth)
  const isSseConnected = useAppStore((state) => state.isSseConnected)
  const [showModal, setShowModal] = useState(false)
  const [isLoading, setIsLoading] = useState(false)

  const fetchHealth = async () => {
    setIsLoading(true)
    try {
      const data = await apiClient.getHealth()
      setHealth(data)
    } catch (err) {
      console.error('Health fetch failed:', err)
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    fetchHealth()
    const timer = setInterval(fetchHealth, 15000)
    return () => clearInterval(timer)
  }, [])

  const getStatusIndicator = () => {
    if (!health) {
      return {
        bg: 'bg-slate-100 text-slate-600',
        dot: 'bg-slate-400',
        text: 'Checking...',
      }
    }
    if (health.fastmcp_status === 'connected' && health.gemini_api_configured) {
      return {
        bg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
        dot: 'bg-emerald-500 animate-pulse',
        text: 'System Ready',
      }
    }
    if (health.fastmcp_status === 'spawning') {
      return {
        bg: 'bg-amber-50 text-amber-700 border-amber-200',
        dot: 'bg-amber-500 animate-ping',
        text: 'Microservice Spawning',
      }
    }
    return {
      bg: 'bg-rose-50 text-rose-700 border-rose-200',
      dot: 'bg-rose-500',
      text: 'Action Needed',
    }
  }

  const indicator = getStatusIndicator()

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setShowModal(!showModal)}
        className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors ${indicator.bg}`}
      >
        <span className={`w-2 h-2 rounded-full ${indicator.dot}`} />
        <span>{indicator.text}</span>
      </button>

      {showModal && (
        <div className="absolute right-0 mt-2 w-80 bg-white rounded-xl shadow-lg border border-slate-200 p-4 z-50 text-left text-xs">
          <div className="flex items-center justify-between pb-3 border-b border-slate-100">
            <div className="flex items-center gap-1.5 font-bold text-slate-800 text-sm">
              <Activity className="w-4 h-4 text-indigo-600" />
              <span>System Diagnostics</span>
            </div>
            <button
              type="button"
              disabled={isLoading}
              onClick={fetchHealth}
              className="text-slate-400 hover:text-slate-600 p-1"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          <div className="py-3 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-slate-500">FastMCP Microservice</span>
              <span className="font-medium flex items-center gap-1">
                {health?.fastmcp_status === 'connected' ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                ) : (
                  <XCircle className="w-3.5 h-3.5 text-rose-600" />
                )}
                {health?.fastmcp_status || 'Unknown'}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-500">Gemini Flash-Lite API</span>
              <span className="font-medium flex items-center gap-1">
                {health?.gemini_api_configured ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                ) : (
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-500" />
                )}
                {health?.gemini_api_configured ? 'Configured' : 'Missing Key'}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-500">Storage Output Dir</span>
              <span className="font-medium flex items-center gap-1">
                {health?.output_dir_writable ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                ) : (
                  <XCircle className="w-3.5 h-3.5 text-rose-600" />
                )}
                {health?.output_dir_writable ? 'Writable' : 'Locked'}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-500">Live SSE Stream</span>
              <span className="font-medium flex items-center gap-1">
                {isSseConnected ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                ) : (
                  <XCircle className="w-3.5 h-3.5 text-rose-600" />
                )}
                {isSseConnected ? 'Connected' : 'Disconnected'}
              </span>
            </div>
          </div>

          <div className="pt-2 border-t border-slate-100 text-[11px] text-slate-400">
            Microservice port: 8001 • UI port: 8000
          </div>
        </div>
      )}
    </div>
  )
}
