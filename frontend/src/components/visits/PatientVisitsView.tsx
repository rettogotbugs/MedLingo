import React, { useState } from 'react';
import { useMedLingo } from '../../context/MedLingoContext';
import { medlingoApi } from '../../api/medlingoApi';
import { Encounter } from '../../types/medlingo';
import { DataTable, ColumnDef } from '../ui/DataTable';
import { VisitStatusIndicator } from '../ui/VisitStatusIndicator';
import { Button } from '../ui/Button';
import { Search, Trash2, ArrowUpDown } from 'lucide-react';

export const PatientVisitsView: React.FC = () => {
  const {
    encounters,
    languages,
    searchQuery,
    setSearchQuery,
    selectEncounter,
    setActiveTab,
    removeEncounterFromState,
    addToast,
  } = useMedLingo();

  const [statusFilter, setStatusFilter] = useState<'all' | 'awaiting' | 'reviewed' | 'care_approved'>('all');
  const [langFilter, setLangFilter] = useState('all');
  const [sortBy, setSortBy] = useState<'date_desc' | 'date_asc' | 'name_asc'>('date_desc');

  const getLangName = (code: string) => {
    const l = languages.find(item => item.code === code);
    return l ? `${l.name} (${l.native_name})` : code.toUpperCase();
  };

  const formatDate = (iso: string) => {
    try {
      return new Date(iso).toLocaleDateString('en-IN', {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      });
    } catch {
      return iso;
    }
  };

  const filtered = encounters
    .filter(enc => {
      if (statusFilter === 'awaiting' && enc.clinician_reviewed) return false;
      if (statusFilter === 'reviewed' && !enc.clinician_reviewed) return false;
      if (statusFilter === 'care_approved' && !enc.instructions_approved) return false;
      if (langFilter !== 'all' && enc.patient_language_code !== langFilter) return false;
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        return (
          enc.patient_name.toLowerCase().includes(q) ||
          enc.synthetic_id.toLowerCase().includes(q) ||
          enc.structured_summary.main_concern.value.toLowerCase().includes(q)
        );
      }
      return true;
    })
    .sort((a, b) => {
      if (sortBy === 'name_asc') return a.patient_name.localeCompare(b.patient_name);
      if (sortBy === 'date_asc') return a.created_at.localeCompare(b.created_at);
      return b.created_at.localeCompare(a.created_at);
    });

  const handleDelete = async (id: string, synId: string) => {
    try {
      await medlingoApi.deleteEncounter(id);
      removeEncounterFromState(id);
      addToast('Record deleted', `Removed ${synId} and any stored audio.`, 'info');
    } catch (err) {
      addToast('Delete failed', err instanceof Error ? err.message : 'Unable to delete record', 'error');
    }
  };

  const columns: ColumnDef<Encounter>[] = [
    {
      key: 'patient',
      header: 'Patient identifier',
      render: row => (
        <div>
          <p className="font-semibold text-[#172B4D]">{row.patient_name}</p>
          <p className="text-xs font-mono text-[#64748B]">{row.synthetic_id}</p>
        </div>
      ),
    },
    {
      key: 'date',
      header: 'Date',
      render: row => <span className="text-xs text-[#64748B] whitespace-nowrap">{formatDate(row.created_at)}</span>,
    },
    {
      key: 'pair',
      header: 'Language pair',
      render: row => (
        <span className="text-xs text-[#172B4D]">
          {getLangName(row.patient_language_code)} → {getLangName(row.clinician_language_code)}
        </span>
      ),
    },
    {
      key: 'review',
      header: 'Review state',
      render: row => <VisitStatusIndicator status={row.status} />,
    },
    {
      key: 'confirm',
      header: 'Patient confirmation',
      render: row => (
        <span className={`text-xs font-medium ${row.patient_confirmed ? 'text-[#15803D]' : 'text-[#64748B]'}`}>
          {row.patient_confirmed ? 'Confirmed' : 'Pending'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Visit details',
      align: 'right',
      render: row => (
        <div className="inline-flex items-center gap-1.5" onClick={e => e.stopPropagation()}>
          <Button variant="secondary" size="sm" onClick={() => selectEncounter(row.id, 'bridge')}>
            Bridge
          </Button>
          <Button variant="ghost" size="sm" onClick={() => selectEncounter(row.id, 'after_visit')}>
            Care
          </Button>
          <button
            type="button"
            onClick={() => handleDelete(row.id, row.synthetic_id)}
            aria-label={`Delete ${row.synthetic_id}`}
            className="p-1.5 rounded-lg text-[#64748B] hover:text-[#B91C1C] hover:bg-[#FEF2F2]"
          >
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#172B4D]">Patient Visit Register</h2>
          <p className="text-xs text-[#64748B]">
            Searchable administrative register of synthetic encounters persisted in SQLite.
          </p>
        </div>
        <Button onClick={() => setActiveTab('intake')}>New Patient Intake</Button>
      </div>

      {/* Administrative Search, Filters & Sorting */}
      <div className="bg-white border border-[#DCE3ED] rounded-xl p-3.5 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-[#64748B] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            placeholder="Search patient name, synthetic ID, or concern..."
            aria-label="Search visits"
            className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-[#DCE3ED] bg-[#F5F7FA] focus:bg-white text-sm text-[#172B4D] outline-none focus:border-[#2563EB]"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter by patient language"
            value={langFilter}
            onChange={e => setLangFilter(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-[#DCE3ED] bg-white text-xs text-[#172B4D]"
          >
            <option value="all">All patient languages</option>
            {languages.map(l => (
              <option key={l.code} value={l.code}>
                {l.name} ({l.native_name})
              </option>
            ))}
          </select>

          <div className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-[#DCE3ED] bg-white text-xs">
            <ArrowUpDown className="w-3.5 h-3.5 text-[#64748B]" />
            <select
              aria-label="Sort encounters"
              value={sortBy}
              onChange={e => setSortBy(e.target.value as typeof sortBy)}
              className="bg-transparent text-xs text-[#172B4D] outline-none"
            >
              <option value="date_desc">Newest first</option>
              <option value="date_asc">Oldest first</option>
              <option value="name_asc">Patient A–Z</option>
            </select>
          </div>

          <div className="inline-flex rounded-lg border border-[#DCE3ED] bg-[#F5F7FA] p-0.5 text-xs">
            {[
              { id: 'all', label: `All (${encounters.length})` },
              { id: 'awaiting', label: 'Awaiting review' },
              { id: 'care_approved', label: 'Care approved' },
            ].map(tab => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setStatusFilter(tab.id as typeof statusFilter)}
                className={`px-2.5 py-1 rounded-md ${
                  statusFilter === tab.id
                    ? 'bg-white text-[#2563EB] font-semibold border border-[#DCE3ED]'
                    : 'text-[#64748B]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <DataTable
        columns={columns}
        data={filtered}
        rowKey={r => r.id}
        onRowClick={row => selectEncounter(row.id, 'bridge')}
        emptyMessage="No patient visits match the current search or filter."
      />
    </div>
  );
};
