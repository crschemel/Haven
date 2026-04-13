import { useToast } from '../context/ToastContext'

const typeStyles = {
  info: 'border-haven-accent',
  danger: 'border-haven-danger',
  success: 'border-haven-success',
}

const typeIcons = {
  info: (
    <svg className="w-5 h-5 text-haven-accent flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
  ),
  danger: (
    <svg className="w-5 h-5 text-haven-danger flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
    </svg>
  ),
  success: (
    <svg className="w-5 h-5 text-haven-success flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
      <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
    </svg>
  ),
}

export default function ToastContainer() {
  const { toasts, dismissToast } = useToast()

  if (toasts.length === 0) return null

  return (
    <div className="fixed bottom-4 right-4 z-[300] flex flex-col gap-2 pointer-events-none">
      {toasts.map(toast => (
        <div
          key={toast.id}
          className={`
            pointer-events-auto flex items-start gap-3
            bg-haven-surface border-l-4 ${typeStyles[toast.type] || typeStyles.info}
            border border-haven-border rounded-lg shadow-xl
            px-4 py-3 min-w-[320px] max-w-[420px]
            ${toast.exiting ? 'animate-slide-out-right' : 'animate-slide-in-right'}
          `}
        >
          {typeIcons[toast.type] || typeIcons.info}
          <p className="text-haven-text text-sm flex-1 leading-snug">{toast.message}</p>
          <button
            onClick={() => dismissToast(toast.id)}
            className="text-haven-text-muted hover:text-haven-text flex-shrink-0 text-lg leading-none transition-colors"
          >
            &times;
          </button>
        </div>
      ))}
    </div>
  )
}
