import { useMemo, useCallback } from 'react'
import { useApp } from '../context/AppContext'
import { useToast } from '../context/ToastContext'

export function useViolations({ siteId = null, cameraId = null } = {}) {
  const { violations, camerasBySite } = useApp()
  const { addToast } = useToast()

  const filtered = useMemo(() => {
    let src = violations
    if (cameraId) {
      src = src.filter(v => v.camera_id === cameraId)
    } else if (siteId) {
      const cameraIds = new Set(camerasBySite[siteId] || [])
      src = src.filter(v => cameraIds.has(v.camera_id))
    }
    return src
  }, [violations, siteId, cameraId, camerasBySite])

  const acknowledge = useCallback(async (id) => {
    try {
      await window.haven.violations.acknowledge(id)
      addToast('Violation acknowledged', 'success')
    } catch (err) {
      addToast('Failed to acknowledge violation', 'danger')
    }
  }, [addToast])

  return { violations: filtered, acknowledge }
}
