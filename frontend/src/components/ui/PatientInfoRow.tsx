import React from 'react';
import { FieldSource } from '../../types/medlingo';

interface PatientInfoRowProps {
  label: string;
  value: string;
  source: FieldSource;
  editable?: boolean;
  onChange?: (val: string) => void;
}

export const PatientInfoRow: React.FC<PatientInfoRowProps> = ({
  label,
  value,
  source,
  editable = false,
  onChange,
}) => {
  const sourceLabel: Record<FieldSource, { text: string; cls: string }> = {
    patient_reported: { text: 'Patient reported', cls: 'text-[#15803D]' },
    clinician_edited: { text: 'Clinician edited', cls: 'text-[#2563EB]' },
    unknown: { text: 'Not documented', cls: 'text-[#B45309]' },
  };

  const s = sourceLabel[source] || sourceLabel.unknown;

  return (
    <div className="py-2.5 border-b border-[#DCE3ED] last:border-b-0 space-y-1">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-[#64748B]">{label}</span>
        <span className={`text-[11px] font-medium ${s.cls}`}>{s.text}</span>
      </div>
      {editable && onChange ? (
        <input
          type="text"
          value={value}
          onChange={e => onChange(e.target.value)}
          aria-label={label}
          className="w-full px-3 py-1.5 rounded-lg bg-white border border-[#DCE3ED] text-sm text-[#172B4D] focus:outline-none focus:border-[#2563EB]"
        />
      ) : (
        <p className="text-sm text-[#172B4D]">{value}</p>
      )}
    </div>
  );
};
