import React from 'react';
import { useMedLingo } from '../../context/MedLingoContext';
import { Button } from '../ui/Button';
import { DataTable, ColumnDef } from '../ui/DataTable';
import { Download } from 'lucide-react';

interface PairRow {
  pair: string;
  count: number;
}

export const ReportsView: React.FC = () => {
  const { metrics, encounters, addToast } = useMedLingo();

  const handleExportCsv = () => {
    const rows = [
      ['MedLingo Operational Communication Report (Synthetic SQLite Records)'],
      ['Generated', new Date().toISOString()],
      ['Total intakes', String(metrics?.total_intakes ?? encounters.length)],
      ['Awaiting review', String(metrics?.awaiting_review ?? 0)],
      ['Patient confirmed', String(metrics?.patient_confirmed_count ?? 0)],
      ['Care summaries approved', String(metrics?.care_summaries_approved ?? 0)],
      ['Follow-up items recorded', String(metrics?.follow_up_items_recorded ?? 0)],
      ['Manual assist required', String(metrics?.manual_assist_needed ?? 0)],
      [],
      ['Encounter ID', 'Synthetic ID', 'Patient Lang', 'Clinician Lang', 'Status', 'Follow-Up Date'],
      ...encounters.map(e => [
        e.id,
        e.synthetic_id,
        e.patient_language_code,
        e.clinician_language_code,
        e.status,
        e.follow_up_date || 'None',
      ]),
    ];

    const csv = rows.map(r => r.join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'MedLingo_Operational_Report.csv';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
    addToast('Report exported', 'Downloaded MedLingo_Operational_Report.csv', 'success');
  };

  const summaryRows = [
    { label: 'Patient intakes created', value: metrics?.total_intakes ?? encounters.length },
    { label: 'Intakes awaiting clinician review', value: metrics?.awaiting_review ?? 0 },
    { label: 'Patient-confirmed intakes', value: metrics?.patient_confirmed_count ?? 0 },
    { label: 'Clinician-reviewed intakes', value: metrics?.clinician_reviewed_count ?? 0 },
    { label: 'Approved after-visit instruction cards', value: metrics?.care_summaries_approved ?? 0 },
    { label: 'Follow-up dates recorded', value: metrics?.follow_up_items_recorded ?? 0 },
    { label: 'Manual transcription / low-confidence cases', value: metrics?.manual_assist_needed ?? 0 },
  ];

  const pairCols: ColumnDef<PairRow>[] = [
    {
      key: 'pair',
      header: 'Language pair',
      render: row => <span className="font-medium text-[#172B4D]">{row.pair}</span>,
    },
    {
      key: 'count',
      header: 'Encounters recorded',
      align: 'right',
      render: row => <span className="font-mono text-sm font-semibold text-[#172B4D]">{row.count}</span>,
    },
  ];

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#172B4D]">
            Operational Communication Report
          </h2>
          <p className="text-xs text-[#64748B]">
            Computed directly from active synthetic records in SQLite.
          </p>
        </div>
        <Button variant="secondary" onClick={handleExportCsv} icon={<Download className="w-4 h-4" />}>
          Export CSV report
        </Button>
      </div>

      <div className="bg-white border border-[#DCE3ED] rounded-xl divide-y divide-[#DCE3ED]">
        {summaryRows.map(item => (
          <div key={item.label} className="px-5 py-3 flex items-center justify-between text-sm">
            <span className="text-[#64748B]">{item.label}</span>
            <span className="font-mono font-semibold text-[#172B4D]">{item.value}</span>
          </div>
        ))}
      </div>

      <div className="space-y-2.5">
        <h3 className="text-sm font-semibold text-[#172B4D]">Language pairs recorded</h3>
        <DataTable
          columns={pairCols}
          data={metrics?.language_pairs || []}
          rowKey={r => r.pair}
          emptyMessage="No language pairs recorded yet."
        />
      </div>
    </div>
  );
};
