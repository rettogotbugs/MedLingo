import React from 'react';
import { useMedLingo } from '../../context/MedLingoContext';
import { CheckCircle2, AlertCircle, Info, X, AlertTriangle } from 'lucide-react';

export const ToastContainer: React.FC = () => {
  const { toasts, removeToast } = useMedLingo();

  if (toasts.length === 0) return null;

  return (
    <div className="fixed bottom-4 left-4 lg:left-[256px] z-50 flex flex-col gap-2 max-w-sm w-[calc(100%-2rem)] pointer-events-none no-print">
      {toasts.map(toast => {
        const meta = {
          success: {
            border: 'border-l-4 border-l-[#15803D]',
            icon: <CheckCircle2 className="w-4 h-4 text-[#15803D] shrink-0 mt-0.5" />,
          },
          warning: {
            border: 'border-l-4 border-l-[#B45309]',
            icon: <AlertTriangle className="w-4 h-4 text-[#B45309] shrink-0 mt-0.5" />,
          },
          error: {
            border: 'border-l-4 border-l-[#B91C1C]',
            icon: <AlertCircle className="w-4 h-4 text-[#B91C1C] shrink-0 mt-0.5" />,
          },
          info: {
            border: 'border-l-4 border-l-[#2563EB]',
            icon: <Info className="w-4 h-4 text-[#2563EB] shrink-0 mt-0.5" />,
          },
        }[toast.type];

        return (
          <div
            key={toast.id}
            className={`pointer-events-auto flex items-start gap-3 p-3.5 rounded-lg bg-white border border-[#DCE3ED] shadow-sm ${meta.border}`}
          >
            {meta.icon}
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold text-[#172B4D]">{toast.title}</p>
              <p className="text-xs text-[#64748B] mt-0.5 leading-relaxed">{toast.description}</p>
            </div>
            <button
              type="button"
              onClick={() => removeToast(toast.id)}
              className="text-[#64748B] hover:text-[#172B4D] p-0.5"
              aria-label="Dismiss notification"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
};
