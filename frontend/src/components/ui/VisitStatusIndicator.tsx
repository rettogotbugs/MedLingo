import React from 'react';
import { EncounterStatus } from '../../types/medlingo';

interface VisitStatusIndicatorProps {
  status: EncounterStatus;
}

export const VisitStatusIndicator: React.FC<VisitStatusIndicatorProps> = ({ status }) => {
  const map: Record<EncounterStatus, { label: string; dot: string; text: string; bg: string; border: string }> = {
    intake_draft: {
      label: 'Draft',
      dot: 'bg-[#64748B]',
      text: 'text-[#64748B]',
      bg: 'bg-[#F5F7FA]',
      border: 'border-[#DCE3ED]',
    },
    awaiting_review: {
      label: 'Awaiting review',
      dot: 'bg-[#B45309]',
      text: 'text-[#B45309]',
      bg: 'bg-[#FFFBEB]',
      border: 'border-[#FDE68A]',
    },
    clinician_reviewed: {
      label: 'Clinician reviewed',
      dot: 'bg-[#2563EB]',
      text: 'text-[#2563EB]',
      bg: 'bg-[#EFF4FF]',
      border: 'border-[#BFDBFE]',
    },
    care_approved: {
      label: 'Care approved',
      dot: 'bg-[#15803D]',
      text: 'text-[#15803D]',
      bg: 'bg-[#F0FDF4]',
      border: 'border-[#BBF7D0]',
    },
    completed: {
      label: 'Completed',
      dot: 'bg-[#15803D]',
      text: 'text-[#15803D]',
      bg: 'bg-[#F0FDF4]',
      border: 'border-[#BBF7D0]',
    },
  };

  const cfg = map[status] || map.awaiting_review;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-xs font-medium border whitespace-nowrap ${cfg.bg} ${cfg.text} ${cfg.border}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${cfg.dot}`} />
      <span>{cfg.label}</span>
    </span>
  );
};
