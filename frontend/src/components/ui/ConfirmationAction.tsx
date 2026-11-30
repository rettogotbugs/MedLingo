import React from 'react';
import { Button } from './Button';

interface ConfirmationActionProps {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  checkboxLabel: string;
  actionLabel: string;
  onAction: () => void;
  loading?: boolean;
  disabled?: boolean;
}

export const ConfirmationAction: React.FC<ConfirmationActionProps> = ({
  checked,
  onCheckedChange,
  checkboxLabel,
  actionLabel,
  onAction,
  loading = false,
  disabled = false,
}) => {
  return (
    <div className="p-4 rounded-lg bg-[#EFF4FF] border border-[#BFDBFE] space-y-3">
      <label className="flex items-start gap-2.5 cursor-pointer">
        <input
          type="checkbox"
          checked={checked}
          onChange={e => onCheckedChange(e.target.checked)}
          className="w-4 h-4 mt-0.5 rounded border-[#DCE3ED] text-[#2563EB] focus:ring-[#2563EB]"
        />
        <span className="text-sm font-medium text-[#172B4D] leading-snug">{checkboxLabel}</span>
      </label>

      <div className="flex justify-end">
        <Button
          onClick={onAction}
          loading={loading}
          disabled={disabled || !checked}
          size="lg"
        >
          {actionLabel}
        </Button>
      </div>
    </div>
  );
};
