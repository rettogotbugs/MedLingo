import React from 'react';

interface FormFieldProps {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  required?: boolean;
  children: React.ReactNode;
}

export const FormField: React.FC<FormFieldProps> = ({
  id,
  label,
  hint,
  error,
  required,
  children,
}) => {
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-xs font-semibold text-[#172B4D]">
        {label}
        {required && <span className="text-[#B91C1C] ml-0.5">*</span>}
      </label>
      {children}
      {hint && !error && <p className="text-xs text-[#64748B]">{hint}</p>}
      {error && <p className="text-xs text-[#B91C1C]">{error}</p>}
    </div>
  );
};

export const inputBaseClasses =
  'w-full px-3 py-2 rounded-lg bg-white border border-[#DCE3ED] text-sm text-[#172B4D] placeholder-[#64748B]/70 focus:outline-none focus:border-[#2563EB] focus:ring-1 focus:ring-[#2563EB] transition-colors';
