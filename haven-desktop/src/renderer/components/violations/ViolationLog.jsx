import { useMemo, useState, useCallback, useRef, useEffect } from 'react'
import { FixedSizeList } from 'react-window'
import { useViolations } from '../../hooks/useViolations'
import { useApp } from '../../context/AppContext'

const PPE_LABELS = ['Hardhat', 'Safety Vest', 'Gloves', 'Goggles', 'Boots']

const TIME_RANGES = [
  { label: 'Today', value: 'today' },
  { label: '7 Days', value: '7days' },
  { label: 'All', value: 'all' },
]

function formatTime(iso) {
  try {
    const d = new Date(iso)
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch {
    return iso
  }
}

function missingLabel(violation) {
  const ids = violation.missing_ppe || []
  if (!ids.length) return 'Violation'
  return ids.map(id => PPE_LABELS[id] || `Class ${id}`).join(', ')
}

function isWithinRange(timestamp, range) {
  if (range === 'all') return true
  const d = new Date(timestamp)
  const now = new Date()
  if (range === 'today') return d.toDateString() === now.toDateString()
  if (range === '7days') {
    const sevenDaysAgo = new Date(now)
    sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7)
    return d >= sevenDaysAgo
  }
  return true
}

export default function ViolationLog({ siteId = null, cameraId = null, maxRows = 500 }) {
  const { violations, acknowledge } = useViolations({ siteId, cameraId })
  const { cameras, cameraList } = useApp()
  const [cameraFilter, setCameraFilter] = useState('all')
  const [ppeFilters, setPpeFilters] = useState(new Set())
  const [timeRange, setTimeRange] = useState('today')
  const containerRef = useRef(null)
  const [listHeight, setListHeight] = useState(200)

  const cameraMap = useMemo(() => {
    return Object.fromEntries(cameraList.map(c => [c.id, c.name]))
  }, [cameraList])

  const togglePpe = useCallback((idx) => {
    setPpeFilters(prev => {
      const next = new Set(prev)
      if (next.has(idx)) next.delete(idx)
      else next.add(idx)
      return next
    })
  }, [])

  const filtered = useMemo(() => {
    let src = violations

    // Camera filter (only when showing all cameras)
    if (!cameraId && cameraFilter !== 'all') {
      src = src.filter(v => v.camera_id === cameraFilter)
    }

    // PPE class filter
    if (ppeFilters.size > 0) {
      src = src.filter(v => {
        const ids = v.missing_ppe || []
        return ids.some(id => ppeFilters.has(id))
      })
    }

    // Time range filter
    src = src.filter(v => isWithinRange(v.timestamp, timeRange))

    return src.slice(-maxRows).reverse()
  }, [violations, cameraId, maxRows, cameraFilter, ppeFilters, timeRange])

  // Measure container height
  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const observer = new ResizeObserver(entries => {
      for (const entry of entries) {
        setListHeight(entry.contentRect.height)
      }
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const showCamera = !cameraId
  const showAck = true
  const ROW_HEIGHT = 36

  const Row = useCallback(({ index, style }) => {
    const v = filtered[index]
    const missing = missingLabel(v)
    const conf = v.confidence != null ? `${(v.confidence * 100).toFixed(0)}%` : '\u2014'
    const isEven = index % 2 === 0

    return (
      <div
        style={style}
        className={`flex items-center px-3.5 ${isEven ? 'bg-transparent' : 'bg-haven-bg/30'}`}
      >
        <span className="flex-[1.2] text-[13px] text-[#8b949e] overflow-hidden text-ellipsis whitespace-nowrap">
          {formatTime(v.timestamp)}
        </span>
        {showCamera && (
          <span className="flex-[1.4] text-[13px] text-haven-text overflow-hidden text-ellipsis whitespace-nowrap">
            {cameraMap[v.camera_id] || v.camera_id || '\u2014'}
          </span>
        )}
        <span className="flex-[2] text-[13px] text-haven-danger font-medium overflow-hidden text-ellipsis whitespace-nowrap">
          {missing}
        </span>
        <span className="flex-[0.8] text-[13px] text-[#8b949e] overflow-hidden text-ellipsis whitespace-nowrap">
          {conf}
        </span>
        {showAck && (
          <span className="flex-[0.6] flex justify-end">
            {!v.acknowledged && (
              <button
                onClick={() => acknowledge(v.id)}
                className="text-[11px] px-2 py-0.5 rounded bg-haven-accent/15 text-haven-accent hover:bg-haven-accent/25 transition-colors border-none cursor-pointer"
              >
                Ack
              </button>
            )}
          </span>
        )}
      </div>
    )
  }, [filtered, showCamera, cameraMap, acknowledge, showAck])

  // Get available cameras for the filter dropdown
  const filterCameras = useMemo(() => {
    if (siteId) {
      return cameraList.filter(c => c.site_id === siteId)
    }
    return cameraList
  }, [cameraList, siteId])

  return (
    <div className="bg-haven-surface border border-haven-border rounded-[10px] overflow-hidden flex flex-col min-h-0 flex-1">
      {/* Filter controls */}
      <div className="flex flex-wrap items-center gap-3 px-3.5 py-2.5 border-b border-haven-border bg-haven-bg/50">
        {/* Camera dropdown */}
        {showCamera && (
          <select
            value={cameraFilter}
            onChange={e => setCameraFilter(e.target.value)}
            className="bg-haven-bg border border-haven-border rounded-md text-haven-text text-xs px-2 py-1 outline-none"
          >
            <option value="all">All Cameras</option>
            {filterCameras.map(c => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        )}

        {/* PPE class checkboxes */}
        <div className="flex items-center gap-2">
          {PPE_LABELS.map((label, idx) => (
            <label key={idx} className="flex items-center gap-1 text-xs text-haven-text-muted cursor-pointer hover:text-haven-text transition-colors">
              <input
                type="checkbox"
                checked={ppeFilters.has(idx)}
                onChange={() => togglePpe(idx)}
                className="accent-haven-accent w-3 h-3"
              />
              {label}
            </label>
          ))}
        </div>

        {/* Time range */}
        <div className="flex gap-1 ml-auto">
          {TIME_RANGES.map(tr => (
            <button
              key={tr.value}
              onClick={() => setTimeRange(tr.value)}
              className={`
                text-xs px-2 py-0.5 rounded border transition-colors
                ${timeRange === tr.value
                  ? 'bg-haven-accent/20 border-haven-accent/40 text-haven-accent'
                  : 'bg-transparent border-haven-border text-haven-text-muted hover:text-haven-text'
                }
              `}
            >
              {tr.label}
            </button>
          ))}
        </div>
      </div>

      {/* Table header */}
      <div className="flex px-3.5 py-2 border-b border-haven-border bg-haven-bg flex-shrink-0">
        <span className="flex-[1.2] text-haven-text-muted text-[11px] uppercase tracking-wide font-semibold">Time</span>
        {showCamera && <span className="flex-[1.4] text-haven-text-muted text-[11px] uppercase tracking-wide font-semibold">Camera</span>}
        <span className="flex-[2] text-haven-text-muted text-[11px] uppercase tracking-wide font-semibold">Missing PPE</span>
        <span className="flex-[0.8] text-haven-text-muted text-[11px] uppercase tracking-wide font-semibold">Confidence</span>
        {showAck && <span className="flex-[0.6] text-haven-text-muted text-[11px] uppercase tracking-wide font-semibold text-right">Action</span>}
      </div>

      {/* Virtual scrolled rows */}
      <div ref={containerRef} className="flex-1 min-h-0">
        {filtered.length === 0 ? (
          <div className="text-gray-600 text-[13px] py-5 px-3.5 text-center">
            No violations recorded.
          </div>
        ) : (
          <FixedSizeList
            height={listHeight || 200}
            itemCount={filtered.length}
            itemSize={ROW_HEIGHT}
            width="100%"
          >
            {Row}
          </FixedSizeList>
        )}
      </div>
    </div>
  )
}
