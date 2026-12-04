import { useState, useRef, type MouseEvent, type WheelEvent } from 'react'
import { ZoomIn, ZoomOut, RotateCcw, Image as ImageIcon } from 'lucide-react'

interface DocumentViewportProps {
  pageImageUrl?: string
  cropImageUrl?: string
}

export function DocumentViewport({ pageImageUrl, cropImageUrl }: DocumentViewportProps) {
  const [scale, setScale] = useState(1)
  const [position, setPosition] = useState({ x: 0, y: 0 })
  const [isDragging, setIsDragging] = useState(false)
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 })
  const [viewMode, setViewMode] = useState<'crop' | 'page'>(cropImageUrl ? 'crop' : 'page')
  const containerRef = useRef<HTMLDivElement>(null)

  const activeImageUrl = viewMode === 'crop' && cropImageUrl ? cropImageUrl : pageImageUrl

  const handleZoomIn = () => setScale((s) => Math.min(s + 0.25, 3.5))
  const handleZoomOut = () => setScale((s) => Math.max(s - 0.25, 0.5))
  const handleReset = () => {
    setScale(1)
    setPosition({ x: 0, y: 0 })
  }

  const handleWheel = (e: WheelEvent<HTMLDivElement>) => {
    e.preventDefault()
    const zoomFactor = e.deltaY < 0 ? 0.15 : -0.15
    setScale((s) => Math.min(Math.max(s + zoomFactor, 0.5), 3.5))
  }

  const handleMouseDown = (e: MouseEvent<HTMLDivElement>) => {
    if (e.button !== 0) return // Only primary click
    setIsDragging(true)
    setDragStart({ x: e.clientX - position.x, y: e.clientY - position.y })
  }

  const handleMouseMove = (e: MouseEvent<HTMLDivElement>) => {
    if (!isDragging) return
    setPosition({
      x: e.clientX - dragStart.x,
      y: e.clientY - dragStart.y,
    })
  }

  const handleMouseUp = () => {
    setIsDragging(false)
  }

  return (
    <div className="flex flex-col h-full bg-slate-900 rounded-lg overflow-hidden border border-slate-800">
      {/* Top Toolbar */}
      <div className="flex items-center justify-between px-3 py-2 bg-slate-950/80 border-b border-slate-800 text-xs text-slate-300">
        <div className="flex items-center gap-1.5">
          {cropImageUrl && (
            <button
              type="button"
              onClick={() => {
                setViewMode('crop')
                handleReset()
              }}
              className={`px-2.5 py-1 rounded text-xs font-medium transition-colors ${
                viewMode === 'crop'
                  ? 'bg-indigo-600 text-white shadow-xs'
                  : 'text-slate-400 hover:text-white hover:bg-slate-800'
              }`}
            >
              Crop Snippet
            </button>
          )}
          {pageImageUrl && (
            <button
              type="button"
              onClick={() => {
                setViewMode('page')
                handleReset()
              }}
              className={`px-2.5 py-1 rounded text-xs font-medium transition-colors ${
                viewMode === 'page'
                  ? 'bg-indigo-600 text-white shadow-xs'
                  : 'text-slate-400 hover:text-white hover:bg-slate-800'
              }`}
            >
              Full Page
            </button>
          )}
        </div>

        <div className="flex items-center gap-1">
          <span className="text-[11px] text-slate-400 mr-2 font-mono">
            {Math.round(scale * 100)}%
          </span>
          <button
            type="button"
            onClick={handleZoomIn}
            title="Zoom In"
            className="p-1 hover:bg-slate-800 rounded text-slate-300 hover:text-white"
          >
            <ZoomIn className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={handleZoomOut}
            title="Zoom Out"
            className="p-1 hover:bg-slate-800 rounded text-slate-300 hover:text-white"
          >
            <ZoomOut className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={handleReset}
            title="Reset View"
            className="p-1 hover:bg-slate-800 rounded text-slate-300 hover:text-white"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Viewport Canvas */}
      <div
        ref={containerRef}
        onWheel={handleWheel}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        className={`flex-1 relative overflow-hidden flex items-center justify-center select-none ${
          isDragging ? 'cursor-grabbing' : 'cursor-grab'
        }`}
      >
        {activeImageUrl ? (
          <div
            style={{
              transform: `translate(${position.x}px, ${position.y}px) scale(${scale})`,
              transformOrigin: 'center center',
              transition: isDragging ? 'none' : 'transform 0.05s ease-out',
            }}
            className="max-w-none max-h-none pointer-events-none"
          >
            <img
              src={activeImageUrl}
              alt="Waybill Preview"
              className="max-h-[600px] object-contain rounded shadow-lg bg-white"
              draggable={false}
            />
          </div>
        ) : (
          <div className="flex flex-col items-center text-slate-500 gap-2">
            <ImageIcon className="w-8 h-8 stroke-1" />
            <span className="text-xs">No preview image available</span>
          </div>
        )}
      </div>
    </div>
  )
}
