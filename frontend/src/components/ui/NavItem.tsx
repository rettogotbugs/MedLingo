import React from 'react';

interface NavItemProps {
  label: string;
  icon: React.ElementType;
  active: boolean;
  badge?: string | number;
  onClick: () => void;
}

export const NavItem: React.FC<NavItemProps> = ({
  label,
  icon: Icon,
  active,
  badge,
  onClick,
}) => {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563EB] ${
        active
          ? 'bg-[#1E3A68] text-white font-medium border-l-2 border-[#2563EB]'
          : 'text-slate-300 hover:text-white hover:bg-[#1E3A68]/50 font-normal'
      }`}
    >
      <span className="flex items-center gap-2.5 min-w-0">
        <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-[#60A5FA]' : 'text-slate-400'}`} />
        <span className="truncate">{label}</span>
      </span>

      {badge !== undefined && (
        <span
          className={`text-xs px-1.5 py-0.5 rounded font-medium shrink-0 ${
            active ? 'bg-[#2563EB] text-white' : 'bg-[#1E3A68] text-slate-300'
          }`}
        >
          {badge}
        </span>
      )}
    </button>
  );
};
