import React, { useState } from 'react';
import { ClinicRegionPreset, LanguageCapability } from '../../types/medlingo';
import { getCapabilityBadge, sortLanguagesByRegion } from '../../data/languageRegistry';
import { Search, Check } from 'lucide-react';

interface LanguageSelectorProps {
  languages: LanguageCapability[];
  selectedCode: string;
  onSelect: (code: string) => void;
  region?: ClinicRegionPreset;
  label?: string;
}

export const LanguageSelector: React.FC<LanguageSelectorProps> = ({
  languages,
  selectedCode,
  onSelect,
  region,
  label = 'Spoken language',
}) => {
  const [query, setQuery] = useState('');
  const sorted = sortLanguagesByRegion(languages, region).filter(
    l =>
      l.name.toLowerCase().includes(query.toLowerCase()) ||
      l.native_name.toLowerCase().includes(query.toLowerCase()) ||
      l.script.toLowerCase().includes(query.toLowerCase())
  );

  const indianLanguages = sorted.filter(l => l.category !== 'international');
  const internationalLanguages = sorted.filter(l => l.category === 'international');

  const renderGrid = (items: LanguageCapability[]) => (
    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
      {items.map(lang => {
        const isSelected = selectedCode === lang.code;
        const cap = getCapabilityBadge(lang);
        return (
          <button
            key={lang.code}
            type="button"
            onClick={() => onSelect(lang.code)}
            className={`p-3 rounded-lg border text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB] ${
              isSelected
                ? 'bg-[#EFF4FF] border-[#2563EB]'
                : 'bg-white border-[#DCE3ED] hover:bg-[#F5F7FA]'
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="text-sm font-semibold text-[#172B4D] truncate">{lang.native_name}</p>
                <p className="text-xs text-[#64748B] truncate">{lang.name}</p>
              </div>
              {isSelected && <Check className="w-4 h-4 text-[#2563EB] shrink-0 mt-0.5" />}
            </div>
            <span className={`inline-block mt-2 px-1.5 py-0.5 rounded border text-[10px] font-medium ${cap.classes}`}>
              {cap.label}
            </span>
          </button>
        );
      })}
    </div>
  );

  return (
    <div className="space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div>
          <p className="text-sm font-semibold text-[#172B4D]">{label}</p>
          {region && (
            <p className="text-xs text-[#64748B]">
              Ordered by regional priority ({region.name})
            </p>
          )}
        </div>
        <div className="relative w-full sm:w-64">
          <Search className="w-3.5 h-3.5 text-[#64748B] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Search 22 Indian & intl languages..."
            aria-label="Search languages"
            className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-[#DCE3ED] bg-white text-xs text-[#172B4D] placeholder-[#64748B]/70 focus:outline-none focus:border-[#2563EB]"
          />
        </div>
      </div>

      <div className="max-h-72 overflow-y-auto pr-1 space-y-4">
        {indianLanguages.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs font-semibold text-[#64748B]">
              Indian Languages (22 Scheduled + English)
            </p>
            {renderGrid(indianLanguages)}
          </div>
        )}
        {internationalLanguages.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs font-semibold text-[#64748B]">International Languages</p>
            {renderGrid(internationalLanguages)}
          </div>
        )}
      </div>
    </div>
  );
};
