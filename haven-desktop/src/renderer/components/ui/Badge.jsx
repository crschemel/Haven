const variants = {
  success: 'bg-haven-success/10 text-haven-success',
  warning: 'bg-yellow-500/10 text-yellow-500',
  danger: 'bg-haven-danger/10 text-haven-danger',
  info: 'bg-haven-accent/10 text-haven-accent',
  neutral: 'bg-haven-text-muted/10 text-haven-text-muted',
}

export default function Badge({ children, variant = 'neutral', className = '' }) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-xl text-xs font-semibold ${variants[variant] || variants.neutral} ${className}`}
    >
      {children}
    </span>
  )
}
