import React, { useEffect } from 'react';
import { X } from 'lucide-react';

interface ModalDrawerProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  variant?: 'modal' | 'drawer';
  children: React.ReactNode;
}

export const ModalDrawer: React.FC<ModalDrawerProps> = ({
  open,
  onClose,
  title,
  subtitle,
  variant = 'modal',
  children,
}) => {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex bg-[#101D35]/40 transition-opacity"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={onClose}
    >
      <div
        onClick={e => e.stopPropagation()}
        className={
          variant === 'drawer'
            ? 'ml-auto h-full w-full max-w-md bg-white border-l border-[#DCE3ED] flex flex-col'
            : 'm-auto w-full max-w-lg mx-4 bg-white border border-[#DCE3ED] rounded-xl flex flex-col max-h-[85vh]'
        }
      >
        <div className="px-6 py-4 border-b border-[#DCE3ED] flex items-start justify-between gap-4">
          <div>
            <h3 className="text-base font-semibold text-[#172B4D]">{title}</h3>
            {subtitle && <p className="text-xs text-[#64748B] mt-0.5">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-[#64748B] hover:text-[#172B4D] hover:bg-[#F5F7FA]"
            aria-label="Close"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-6 overflow-y-auto flex-1">{children}</div>
      </div>
    </div>
  );
};
