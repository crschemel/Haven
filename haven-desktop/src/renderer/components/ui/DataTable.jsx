import { useState, useMemo } from 'react'
import EmptyState from './EmptyState'

export default function DataTable({ columns, data, emptyTitle = 'No data', emptyDescription = '' }) {
  const [sortKey, setSortKey] = useState(null)
  const [sortDir, setSortDir] = useState('asc')

  function handleSort(key) {
    if (!key) return
    if (sortKey === key) {
      setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    } else {
      setSortKey(key)
      setSortDir('asc')
    }
  }

  const sorted = useMemo(() => {
    if (!sortKey) return data
    return [...data].sort((a, b) => {
      const av = a[sortKey]
      const bv = b[sortKey]
      if (av == null && bv == null) return 0
      if (av == null) return 1
      if (bv == null) return -1
      const cmp = typeof av === 'string' ? av.localeCompare(bv) : av - bv
      return sortDir === 'asc' ? cmp : -cmp
    })
  }, [data, sortKey, sortDir])

  if (data.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />
  }

  return (
    <div className="bg-haven-surface border border-haven-border rounded-lg overflow-hidden">
      <table className="w-full border-collapse">
        <thead>
          <tr className="border-b border-haven-border bg-haven-bg">
            {columns.map(col => (
              <th
                key={col.key}
                className={`text-left text-haven-text-muted text-[11px] uppercase tracking-wide font-semibold px-4 py-2.5 ${col.sortable !== false ? 'cursor-pointer hover:text-haven-text select-none' : ''} ${col.className || ''}`}
                onClick={() => col.sortable !== false && handleSort(col.key)}
              >
                <span className="flex items-center gap-1">
                  {col.label}
                  {sortKey === col.key && (
                    <span className="text-haven-accent">{sortDir === 'asc' ? '\u2191' : '\u2193'}</span>
                  )}
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((row, i) => (
            <tr
              key={row.id || i}
              className={`border-b border-haven-border last:border-b-0 ${i % 2 === 0 ? '' : 'bg-haven-bg/30'} hover:bg-haven-surface-raised/50 transition-colors`}
            >
              {columns.map(col => (
                <td key={col.key} className={`px-4 py-2.5 text-sm text-haven-text ${col.className || ''}`}>
                  {col.render ? col.render(row[col.key], row) : (row[col.key] ?? '\u2014')}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
