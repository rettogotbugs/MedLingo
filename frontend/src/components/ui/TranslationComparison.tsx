import React from 'react';

interface TranslationComparisonProps {
  left: React.ReactNode;
  right: React.ReactNode;
  hideLeftOnPrint?: boolean;
}

export const TranslationComparison: React.FC<TranslationComparisonProps> = ({
  left,
  right,
  hideLeftOnPrint = false,
}) => {
  return (
    <div className="bg-white border border-[#DCE3ED] rounded-xl grid grid-cols-1 lg:grid-cols-2 print:block divide-y lg:divide-y-0 lg:divide-x divide-[#DCE3ED]">
      <div className={`p-5 sm:p-6 space-y-5 ${hideLeftOnPrint ? 'no-print' : ''}`}>{left}</div>
      <div className="p-5 sm:p-6 space-y-5 print:p-6">{right}</div>
    </div>
  );
};
