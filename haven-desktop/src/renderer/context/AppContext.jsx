import { createContext, useContext, useEffect, useReducer, useState, useCallback } from 'react'
import { useToast } from './ToastContext'

const AppContext = createContext(null)

const MAX_VIOLATIONS = 1000

const PPE_LABELS = ['Hardhat', 'Safety Vest', 'Gloves', 'Goggles', 'Boots']

function appReducer(state, action) {
  switch (action.type) {
    case 'SET_SITES':
      return { ...state, sites: action.sites }
    case 'SET_CAMERAS': {
      const cameras = {}
      const camerasBySite = {}
      action.cameras.forEach(cam => {
        cameras[cam.id] = cam
        if (!camerasBySite[cam.site_id]) camerasBySite[cam.site_id] = []
        camerasBySite[cam.site_id].push(cam.id)
      })
      return { ...state, cameras, camerasBySite }
    }
    case 'ADD_VIOLATION': {
      const combined = [...state.violations, action.violation]
      return { ...state, violations: combined.slice(-MAX_VIOLATIONS) }
    }
    case 'UPDATE_STATS': {
      return {
        ...state,
        stats: { ...state.stats, [action.cameraId]: action.stats },
      }
    }
    case 'UPDATE_CAMERA_STATUS': {
      const cam = state.cameras[action.cameraId]
      if (!cam) return state
      return {
        ...state,
        cameras: {
          ...state.cameras,
          [action.cameraId]: { ...cam, status: action.status },
        },
      }
    }
    default:
      return state
  }
}

const initialState = {
  sites: [],
  cameras: {},
  camerasBySite: {},
  violations: [],
  stats: {},
}

export function AppProvider({ children }) {
  const [state, dispatch] = useReducer(appReducer, initialState)
  const [devMode, setDevMode] = useState(false)
  const { addToast } = useToast()

  const refreshSites = useCallback(async () => {
    try {
      const sites = await window.haven.sites.list()
      dispatch({ type: 'SET_SITES', sites })
    } catch (err) {
      console.error('Failed to fetch sites:', err)
    }
  }, [])

  const refreshCameras = useCallback(async () => {
    try {
      const cameras = await window.haven.cameras.list()
      dispatch({ type: 'SET_CAMERAS', cameras })
    } catch (err) {
      console.error('Failed to fetch cameras:', err)
    }
  }, [])

  // Load initial data
  useEffect(() => {
    refreshSites()
    refreshCameras()
    window.haven.violations.list({ limit: 200 }).then(v => {
      v.forEach(violation => dispatch({ type: 'ADD_VIOLATION', violation }))
    }).catch(err => console.error('Failed to fetch violations:', err))
  }, [refreshSites, refreshCameras])

  // Subscribe to push events
  useEffect(() => {
    const unsubViolations = window.haven.on.violationsNew(({ violation, cameraName }) => {
      dispatch({ type: 'ADD_VIOLATION', violation })

      const missingIds = violation.missing_ppe || []
      const missingNames = missingIds.map(id => PPE_LABELS[id] || `Class ${id}`).join(', ')
      const msg = `Violation on ${cameraName || 'Unknown'}: Missing ${missingNames || 'PPE'}`
      addToast(msg, 'danger')
    })

    const unsubStats = window.haven.on.statsUpdate(({ cameraId, stats }) => {
      dispatch({ type: 'UPDATE_STATS', cameraId, stats })
    })

    const unsubStatus = window.haven.on.cameraStatus(({ cameraId, status }) => {
      dispatch({ type: 'UPDATE_CAMERA_STATUS', cameraId, status })
    })

    const unsubAlert = window.haven.on.alertFired(({ rule, camera, site }) => {
      addToast(`Alert "${rule?.name}" fired for ${camera?.name || 'camera'} at ${site?.name || 'site'}`, 'danger')
    })

    // Dev panel keyboard shortcut: Ctrl+Shift+D
    const handleKey = (e) => {
      if (e.ctrlKey && e.shiftKey && e.key === 'D') {
        setDevMode(v => !v)
      }
    }
    window.addEventListener('keydown', handleKey)

    return () => {
      unsubViolations?.()
      unsubStats?.()
      unsubStatus?.()
      unsubAlert?.()
      window.removeEventListener('keydown', handleKey)
    }
  }, [addToast])

  const cameraList = Object.values(state.cameras)
  const onlineCount = cameraList.filter(c => c.status === 'online').length
  const todayViolations = state.violations.filter(v => {
    const d = new Date(v.timestamp)
    const now = new Date()
    return d.toDateString() === now.toDateString()
  })

  return (
    <AppContext.Provider value={{
      sites: state.sites,
      cameras: state.cameras,
      camerasBySite: state.camerasBySite,
      cameraList,
      onlineCount,
      violations: state.violations,
      todayViolations,
      stats: state.stats,
      devMode,
      setDevMode,
      refreshSites,
      refreshCameras,
    }}>
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  return useContext(AppContext)
}
