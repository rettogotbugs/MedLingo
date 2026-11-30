import React from 'react';
import { AlertCircle, Inbox, Loader2 } from 'lucide-react';
import { Button } from './Button';

export const LoadingState: React.FC<{ label?: string }> = ({
  label = 'Loading clinical records...',
}) => (
  <div className="bg-white border border-[#DCE3ED] rounded-lg p-12 flex flex-col items-center justify-center gap-3 text-[#64748B]">
    <Loader2 className="w-5 h-5 animate-spin text-[#2563EB]" />
    <p className="text-sm">{label}</p>
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}> = ({ title, description, actionLabel, onAction }) => (
  <div className="bg-white border border-[#DCE3ED] rounded-lg p-10 text-center space-y-3">
    <div className="w-10 h-10 rounded-lg bg-[#EFF4FF] text-[#2563EB] flex items-center justify-center mx-auto">
      <Inbox className="w-5 h-5" />
    </div>
    <div className="space-y-1 max-w-md mx-auto">
      <h3 className="text-sm font-semibold text-[#172B4D]">{title}</h3>
      <p className="text-xs text-[#64748B] leading-relaxed">{description}</p>
    </div>
    {actionLabel && onAction && (
      <div className="pt-1">
        <Button size="sm" onClick={onAction}>
          {actionLabel}
        </Button>
      </div>
    )}
  </div>
);

export const ErrorState: React.FC<{
  title?: string;
  message: string;
  onRetry?: () => void;
}> = ({ title = 'Connection issue', message, onRetry }) => (
  <div className="bg-[#FEF2F2] border border-[#FECACA] rounded-lg p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
    <div className="flex items-start gap-2.5 text-sm text-[#B91C1C]">
      <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
      <div>
        <p className="font-semibold">{title}</p>
        <p className="text-xs mt-0.5 text-[#991B1B]">{message}</p>
      </div>
    </div>
    {onRetry && (
      <Button variant="secondary" size="sm" onClick={onRetry}>
        Retry
      </Button>
    )}
  </div>
);
