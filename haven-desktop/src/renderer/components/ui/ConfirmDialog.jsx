import Modal from './Modal'

export default function ConfirmDialog({ title, message, confirmLabel = 'Confirm', danger = false, onConfirm, onCancel }) {
  return (
    <Modal title={title} onClose={onCancel} width="w-[380px]">
      <div className="px-5 py-4">
        <p className="text-haven-text text-sm leading-relaxed">{message}</p>
      </div>
      <div className="flex gap-2 justify-end px-5 py-3 border-t border-haven-border">
        <button
          className="border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer bg-haven-surface-raised text-haven-text hover:bg-haven-border transition-colors"
          onClick={onCancel}
        >
          Cancel
        </button>
        <button
          className={`border-none rounded-md px-4 py-2 font-semibold text-[13px] cursor-pointer text-white transition-colors ${danger ? 'bg-haven-danger hover:bg-red-600' : 'bg-haven-accent hover:bg-orange-600'}`}
          onClick={onConfirm}
        >
          {confirmLabel}
        </button>
      </div>
    </Modal>
  )
}
