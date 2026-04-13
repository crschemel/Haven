import { createContext, useContext, useEffect, useReducer, useState, useCallback } from 'react'
import { useToast } from './ToastContext'

const AppContext = createContext(null)

const MAX_VIOLATIONS = 1000

const PPE_LABELS = ['Hardhat', 'Safety Vest', 'Gloves', 'Goggles', 'Boots']

function piReducer(state, action) {
  switch (action.type) {
    case 'SET_ALL':
      return action.pis.reduce((acc, pi) => ({ ...acc, [pi.id]: pi }), {})
    case 'ADD':
      return { ...state, [action.pi.id]: action.pi }
    case 'REMOVE': {
      const next = { ...state }
      delete next[action.id]
      return next
    }
    case 'STATUS': {
      const pi = state[action.id]
      if (!pi) return state
      return { ...state, [action.id]: { ...pi, status: action.status } }
    }
    case 'STATS': {
      const pi = state[action.id]
      if (!pi) return state
      return { ...state, [action.id]: { ...pi, stats: action.stats } }
    }
    default:
      return state
  }
}

export function AppProvider({ children }) {
  const [pis, dispatch] = useReducer(piReducer, {})
  const [violations, setViolations] = useState([])
  const [devMode, setDevMode] = useState(false)
  const [selectedPiId, setSelectedPiId] = useState(null)
  const { addToast } = useToast()

  // Load initial Pi list and violations from main process
  useEffect(() => {
    window.haven.getPis().then(list => {
      dispatch({ type: 'SET_ALL', pis: list })
    })
    window.haven.getViolations({ limit: 200 }).then(v => {
      setViolations(v)
    })
  }, [])

  // Subscribe to push events
  useEffect(() => {
    const unsubViolations = window.haven.onViolationsNew(({ violations: newV }) => {
      setViolations(prev => {
        const combined = [...prev, ...newV]
        return combined.slice(-MAX_VIOLATIONS)
      })

      // Fire toasts for new violations
      newV.forEach(v => {
        const piName = pis[v.pi_id]?.name || v.pi_id || 'Unknown'
        const missingIds = v.missing_ppe || []
        const missingNames = missingIds.map(id => PPE_LABELS[id] || `Class ${id}`).join(', ')
        const msg = `Violation detected on ${piName}: Missing ${missingNames || 'PPE'}`
        addToast(msg, 'danger')
      })
    })

    const unsubStats = window.haven.onStatsUpdate(({ id, stats }) => {
      dispatch({ type: 'STATS', id, stats })
    })

    const unsubStatus = window.haven.onPiStatusChange(({ id, status }) => {
      dispatch({ type: 'STATUS', id, status })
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
      window.removeEventListener('keydown', handleKey)
    }
  }, [pis, addToast])

  async function addPi(config) {
    const pi = await window.haven.addPi(config)
    dispatch({ type: 'ADD', pi })
    return pi
  }

  async function removePi(id) {
    await window.haven.removePi(id)
    dispatch({ type: 'REMOVE', id })
    if (selectedPiId === id) setSelectedPiId(null)
  }

  async function serviceAction(piId, action) {
    return window.haven.serviceAction(piId, action)
  }

  const piList = Object.values(pis)
  const onlineCount = piList.filter(p => p.status === 'online').length
  const todayViolations = violations.filter(v => {
    const d = new Date(v.timestamp)
    const now = new Date()
    return d.toDateString() === now.toDateString()
  })

  return (
    <AppContext.Provider value={{
      pis, piList, onlineCount,
      violations, todayViolations,
      devMode, setDevMode,
      selectedPiId, setSelectedPiId,
      addPi, removePi, serviceAction
    }}>
      {children}
    </AppContext.Provider>
  )
}

export function useApp() {
  return useContext(AppContext)
}
