import React from 'react';
import { useMedLingo } from '../../context/MedLingoContext';
import { Encounter } from '../../types/medlingo';
import { Button } from '../ui/Button';
import { DataTable, ColumnDef } from '../ui/DataTable';
import { VisitStatusIndicator } from '../ui/VisitStatusIndicator';
import { EmptyState } from '../ui/States';
import { Mic, ArrowRight } from 'lucide-react';

export const OverviewDashboard: React.FC = () => {
  const { encounters, metrics, languages, settings, setActiveTab, selectEncounter } = useMedLingo();

  const langLabel = (code: string) => {
    const l = languages.find(item => item.code === code);
    return l ? `${l.name} (${l.native_name})` : code.toUpperCase();
  };

  const formatDate = (iso: string) => {
    try {
      return new Date(iso).toLocaleDateString('en-IN', {
        day: 'numeric',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return iso;
    }
  };

  const totalQueue = metrics?.total_intakes ?? encounters.length;
  const awaitingReview = metrics?.awaiting_review ?? encounters.filter(e => !e.clinician_reviewed).length;
  const patientConfirmed = metrics?.patient_confirmed_count ?? encounters.filter(e => e.patient_confirmed).length;
  const careAwaitingApproval = encounters.filter(e => e.clinician_reviewed && !e.instructions_approved).length;

  const queueList = [...encounters].sort((a, b) => Number(a.clinician_reviewed) - Number(b.clinician_reviewed));

  const assameseDemo = encounters.find(e => e.id === 'enc-asm-001');
  const bengaliDemo = encounters.find(e => e.id === 'enc-ben-002');

  const columns: ColumnDef<Encounter>[] = [
    {
      key: 'patient',
      header: 'Patient',
      render: row => (
        <div>
          <p className="font-semibold text-[#172B4D]">{row.patient_name}</p>
          <p className="text-xs font-mono text-[#64748B]">
            {row.synthetic_id} · {row.age}y {row.gender}
          </p>
        </div>
      ),
    },
    {
      key: 'patient_lang',
      header: 'Patient language',
      render: row => <span className="text-sm text-[#172B4D]">{langLabel(row.patient_language_code)}</span>,
    },
    {
      key: 'clinician_lang',
      header: 'Clinician language',
      render: row => <span className="text-sm text-[#64748B]">{langLabel(row.clinician_language_code)}</span>,
    },
    {
      key: 'date',
      header: 'Visit date',
      render: row => <span className="text-xs text-[#64748B] whitespace-nowrap">{formatDate(row.created_at)}</span>,
    },
    {
      key: 'status',
      header: 'Review status',
      render: row => <VisitStatusIndicator status={row.status} />,
    },
    {
      key: 'action',
      header: 'Action',
      align: 'right',
      render: row => (
        <div className="inline-flex items-center gap-2 whitespace-nowrap" onClick={e => e.stopPropagation()}>
          <Button
            variant={row.clinician_reviewed ? 'secondary' : 'primary'}
            size="sm"
            onClick={() => selectEncounter(row.id, 'bridge')}
          >
            {row.clinician_reviewed ? 'Open bridge' : 'Review'}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => selectEncounter(row.id, 'after_visit')}
          >
            Care card
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      {/* Professional Clinical Overview Header */}
      <div className="bg-white border border-[#DCE3ED] rounded-xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-[#172B4D]">
            Consultation Queue &amp; Overview
          </h2>
          <p className="text-xs text-[#64748B] mt-0.5">
            {settings.clinic_name} · Review patient-confirmed intakes and issue approved instructions.
          </p>
        </div>

        <Button size="md" onClick={() => setActiveTab('intake')} icon={<Mic className="w-4 h-4" />}>
          New Patient Intake
        </Button>
      </div>

      {/* Compact Operational Summary Strip */}
      <div className="bg-white border border-[#DCE3ED] rounded-xl grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-[#DCE3ED]">
        <div className="p-4">
          <p className="text-xs font-medium text-[#64748B]">Today&apos;s consultations</p>
          <p className="text-2xl font-bold text-[#172B4D] mt-1">{totalQueue}</p>
        </div>
        <div className="p-4">
          <p className="text-xs font-medium text-[#64748B]">Awaiting clinician review</p>
          <p className="text-2xl font-bold text-[#B45309] mt-1">{awaitingReview}</p>
        </div>
        <div className="p-4">
          <p className="text-xs font-medium text-[#64748B]">Patient-confirmed intakes</p>
          <p className="text-2xl font-bold text-[#15803D] mt-1">{patientConfirmed}</p>
        </div>
        <div className="p-4">
          <p className="text-xs font-medium text-[#64748B]">Instructions awaiting approval</p>
          <p className="text-2xl font-bold text-[#2563EB] mt-1">{careAwaitingApproval}</p>
        </div>
      </div>

      {/* Consultation Queue Table */}
      <section className="space-y-3" aria-label="Consultation queue">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-[#172B4D]">Consultation Queue</h3>
            <p className="text-xs text-[#64748B]">
              Pending clinician reviews are prioritized at the top of the queue.
            </p>
          </div>
          <Button variant="ghost" size="sm" onClick={() => setActiveTab('visits')}>
            <span>View all visits</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Button>
        </div>

        {queueList.length === 0 ? (
          <EmptyState
            title="No consultations queued"
            description="Start a new patient voice intake to capture symptoms and translate for clinician review."
            actionLabel="New Patient Intake"
            onAction={() => setActiveTab('intake')}
          />
        ) : (
          <DataTable
            columns={columns}
            data={queueList}
            rowKey={r => r.id}
            onRowClick={row => selectEncounter(row.id, 'bridge')}
          />
        )}
      </section>

      {/* Institutional Quick-Open Synthetic Demonstration Scenarios */}
      {(assameseDemo || bengaliDemo) && (
        <section className="space-y-2.5">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#64748B]">
            Verified Synthetic Demonstrations
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {assameseDemo && (
              <div className="bg-white border border-[#DCE3ED] rounded-xl p-4 flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-[#172B4D]">
                    Assamese → English · {assameseDemo.patient_name}
                  </p>
                  <p className="text-xs text-[#64748B] truncate mt-0.5">
                    End-to-end Assamese intake, English bridge &amp; approved Assamese care card
                  </p>
                </div>
                <Button variant="subtle" size="sm" onClick={() => selectEncounter(assameseDemo.id, 'bridge')}>
                  Open
                </Button>
              </div>
            )}
            {bengaliDemo && (
              <div className="bg-white border border-[#DCE3ED] rounded-xl p-4 flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-[#172B4D]">
                    Bengali → Hindi · {bengaliDemo.patient_name}
                  </p>
                  <p className="text-xs text-[#64748B] truncate mt-0.5">
                    Regional Bengali consultation queued for clinician review in Hindi
                  </p>
                </div>
                <Button variant="subtle" size="sm" onClick={() => selectEncounter(bengaliDemo.id, 'bridge')}>
                  Review
                </Button>
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
};
