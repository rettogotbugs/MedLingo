import React from 'react';
import { ConfidenceLevel } from '../../types/medlingo';
import { getBadgeClasses, getTranslationProviderMeta } from '../../utils/providerLabels';

interface ConfidenceIndicatorProps {
  level: ConfidenceLevel;
  note?: string;
  providerUsed?: string | null;
  translationFailed?: boolean;
}

export const ConfidenceIndicator: React.FC<ConfidenceIndicatorProps> = ({
  level,
  note,
  providerUsed,
  translationFailed,
}) => {
  const providerMeta = providerUsed || translationFailed
    ? getTranslationProviderMeta(providerUsed, translationFailed)
    : null;

  const isDemoHigh = level === 'high' && providerUsed === 'demo_phrase_engine';
  const effectiveLevel: ConfidenceLevel = translationFailed ? 'low' : level;

  const styles: Record<ConfidenceLevel, { label: string; dot: string; text: string; bg: string; border: string }> = {
    high: {
      label: isDemoHigh
        ? 'Demo mode · Preloaded synthetic phrase match'
        : 'High confidence · Direct / normalized match',
      dot: isDemoHigh ? 'bg-[#B45309]' : 'bg-[#15803D]',
      text: isDemoHigh ? 'text-[#B45309]' : 'text-[#15803D]',
      bg: isDemoHigh ? 'bg-[#FFFBEB]' : 'bg-[#F0FDF4]',
      border: isDemoHigh ? 'border-[#FDE68A]' : 'border-[#BBF7D0]',
    },
    moderate: {
      label: 'Moderate confidence · Verify terms with patient',
      dot: 'bg-[#B45309]',
      text: 'text-[#B45309]',
      bg: 'bg-[#FFFBEB]',
      border: 'border-[#FDE68A]',
    },
    low: {
      label: translationFailed
        ? 'Fallback only · Not an ML translation'
        : 'Low confidence · Manual clinician verification required',
      dot: 'bg-[#B91C1C]',
      text: 'text-[#B91C1C]',
      bg: 'bg-[#FEF2F2]',
      border: 'border-[#FECACA]',
    },
  };

  const s = styles[effectiveLevel] || styles.moderate;

  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-xs font-medium border ${s.bg} ${s.text} ${s.border}`}
        >
          <span className={`w-1.5 h-1.5 rounded-full ${s.dot}`} />
          <span>{s.label}</span>
        </span>
        {providerMeta && (!translationFailed || providerMeta.tone !== 'fallback') && (
          <span
            className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${getBadgeClasses(
              providerMeta.tone
            )}`}
          >
            {providerMeta.label}
          </span>
        )}
      </div>
      {note && <p className="text-xs text-[#64748B] leading-relaxed">{note}</p>}
    </div>
  );
};
