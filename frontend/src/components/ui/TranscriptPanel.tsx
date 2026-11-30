import React from 'react';
import { UnclearSpan } from '../../types/medlingo';

interface TranscriptPanelProps {
  title: string;
  subtitle?: string;
  transcript: string;
  unclearSpans?: UnclearSpan[];
  onSelectUnclear?: (span: UnclearSpan) => void;
  badgeText?: string;
}

export const TranscriptPanel: React.FC<TranscriptPanelProps> = ({
  title,
  subtitle,
  transcript,
  unclearSpans = [],
  onSelectUnclear,
  badgeText,
}) => {
  const renderHighlightedTranscript = () => {
    if (!transcript) return <span className="text-[#64748B]">No transcript recorded.</span>;
    if (unclearSpans.length === 0) return transcript;

    const phrases = unclearSpans.map(u => u.phrase).filter(Boolean);
    if (phrases.length === 0) return transcript;

    const escaped = phrases.map(p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
    const regex = new RegExp(`(${escaped.join('|')})`, 'g');
    const parts = transcript.split(regex);

    return parts.map((part, idx) => {
      const matched = unclearSpans.find(u => u.phrase === part);
      if (!matched) return <React.Fragment key={idx}>{part}</React.Fragment>;
      return (
        <button
          key={idx}
          type="button"
          onClick={() => onSelectUnclear?.(matched)}
          title={`${matched.reason} — Click for clarification note`}
          className="inline underline decoration-[#B45309] decoration-2 underline-offset-4 bg-[#FEF3C7] px-1 rounded text-[#172B4D] hover:bg-[#FDE68A] transition-colors"
        >
          {part}
        </button>
      );
    });
  };

  return (
    <div className="space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-[#172B4D]">{title}</h3>
          {subtitle && <p className="text-xs text-[#64748B] mt-0.5">{subtitle}</p>}
        </div>
        {badgeText && (
          <span className="text-xs font-medium text-[#15803D] bg-[#F0FDF4] border border-[#BBF7D0] px-2.5 py-0.5 rounded-md shrink-0">
            {badgeText}
          </span>
        )}
      </div>

      <div className="p-4 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] text-[15px] leading-relaxed text-[#172B4D] whitespace-pre-line">
        {renderHighlightedTranscript()}
      </div>

      {unclearSpans.length > 0 && (
        <p className="text-xs text-[#B45309]">
          Amber-highlighted terms indicate colloquial or uncertain segments. Click any highlighted word for context.
        </p>
      )}
    </div>
  );
};
