import { Link } from 'react-router-dom'

export default function PageHeader({ title, breadcrumbs = [], actions }) {
  return (
    <div className="flex items-center justify-between gap-4 flex-shrink-0">
      <div className="flex flex-col gap-1 min-w-0">
        {breadcrumbs.length > 0 && (
          <nav className="flex items-center gap-1.5 text-xs text-haven-text-muted">
            {breadcrumbs.map((crumb, i) => (
              <span key={i} className="flex items-center gap-1.5">
                {i > 0 && <span className="text-haven-border">/</span>}
                {crumb.to ? (
                  <Link to={crumb.to} className="hover:text-haven-text transition-colors text-haven-text-muted no-underline">
                    {crumb.label}
                  </Link>
                ) : (
                  <span className="text-haven-text-muted">{crumb.label}</span>
                )}
              </span>
            ))}
          </nav>
        )}
        <h1 className="text-haven-text text-2xl font-bold m-0 truncate">{title}</h1>
      </div>
      {actions && <div className="flex items-center gap-2 flex-shrink-0">{actions}</div>}
    </div>
  )
}
