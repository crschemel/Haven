import { useEffect, useState } from 'react'

export default function Modal({ title, children, onClose, width = 'w-[440px]' }) {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    requestAnimationFrame(() => setVisible(true))
  }, [])

  function handleClose() {
    setVisible(false)
    setTimeout(onClose, 200)
  }

  return (
    <div
      className={`fixed inset-0 bg-black/60 flex items-center justify-center z-[100] transition-opacity duration-200 ${visible ? 'opacity-100' : 'opacity-0'}`}
      onClick={e => e.target === e.currentTarget && handleClose()}
    >
      <div
        className={`bg-haven-surface border border-haven-border rounded-[10px] ${width} max-h-[85vh] flex flex-col overflow-hidden transition-all duration-200 ${visible ? 'scale-100 opacity-100' : 'scale-95 opacity-0'}`}
      >
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-haven-border flex-shrink-0">
          <span className="text-haven-text font-semibold text-[15px]">{title}</span>
          <button
            className="bg-transparent border-none text-haven-text-muted hover:text-haven-text cursor-pointer text-xl leading-none p-0 transition-colors"
            onClick={handleClose}
          >
            &times;
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto">
          {children}
        </div>
      </div>
    </div>
  )
}
