export default function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center py-16 px-4">
      {Icon && (
        <div className="text-haven-text-muted mb-4 opacity-40">
          <Icon />
        </div>
      )}
      <h3 className="text-haven-text text-lg font-semibold m-0">{title}</h3>
      {description && (
        <p className="text-haven-text-muted text-sm mt-1.5 text-center max-w-md">{description}</p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
