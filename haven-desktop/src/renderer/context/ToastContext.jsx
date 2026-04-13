import { createContext, useContext, useState, useCallback, useRef } from 'react'

const ToastContext = createContext(null)

const MAX_VISIBLE = 3

let nextId = 0

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const dismissingRef = useRef(new Set())

  const addToast = useCallback((message, type = 'info') => {
    const id = ++nextId
    setToasts(prev => {
      const next = [...prev, { id, message, type, exiting: false }]
      // Keep only last MAX_VISIBLE
      if (next.length > MAX_VISIBLE) {
        return next.slice(-MAX_VISIBLE)
      }
      return next
    })

    // Auto-dismiss after 5 seconds
    setTimeout(() => {
      dismissToast(id)
    }, 5000)

    return id
  }, [])

  const dismissToast = useCallback((id) => {
    if (dismissingRef.current.has(id)) return
    dismissingRef.current.add(id)

    // Mark as exiting for animation
    setToasts(prev => prev.map(t => t.id === id ? { ...t, exiting: true } : t))

    // Remove after animation
    setTimeout(() => {
      setToasts(prev => prev.filter(t => t.id !== id))
      dismissingRef.current.delete(id)
    }, 300)
  }, [])

  return (
    <ToastContext.Provider value={{ toasts, addToast, dismissToast }}>
      {children}
    </ToastContext.Provider>
  )
}

export function useToast() {
  return useContext(ToastContext)
}
