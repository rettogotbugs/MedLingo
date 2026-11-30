import {
  CapabilitiesResponse,
  ClinicSettings,
  Encounter,
  HealthResponse,
  InputSource,
  IntakeTranscribeResponse,
  OperationalMetrics,
  ProcessingMode,
  QualityStatus,
  StructuredIntakeSummary,
} from '../types/medlingo';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';
const REQUEST_TIMEOUT_MS = 90_000;

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: init?.signal || controller.signal,
    });
    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const errBody = await res.json();
        if (errBody?.detail) detail = String(errBody.detail);
      } catch {
        // ignore non-json body
      }
      throw new ApiError(detail, res.status);
    }
    return res.json() as Promise<T>;
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError('Request timed out while waiting for the server. Please try again.', 408);
    }
    throw err;
  } finally {
    window.clearTimeout(timer);
  }
}

export const medlingoApi = {
  getHealth: () => requestJson<HealthResponse>('/api/health'),

  getCapabilities: () => requestJson<CapabilitiesResponse>('/api/capabilities'),

  getSettings: () => requestJson<ClinicSettings>('/api/settings'),

  updateSettings: (settings: ClinicSettings) =>
    requestJson<ClinicSettings>('/api/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(settings),
    }),

  listEncounters: () => requestJson<Encounter[]>('/api/encounters'),

  getEncounter: (id: string) => requestJson<Encounter>(`/api/encounters/${id}`),

  transcribeIntake: (params: {
    patient_language_code: string;
    clinician_language_code: string;
    processing_mode: ProcessingMode;
    input_source?: InputSource;
    skip_translation?: boolean;
    manual_transcript?: string;
    demo_scenario_id?: string;
    audio_file?: Blob | File | null;
    onUploadProgress?: (pct: number) => void;
  }): Promise<IntakeTranscribeResponse> => {
    const form = new FormData();
    form.append('patient_language_code', params.patient_language_code);
    form.append('clinician_language_code', params.clinician_language_code);
    form.append('processing_mode', params.processing_mode);
    if (params.input_source) form.append('input_source', params.input_source);
    if (params.skip_translation !== undefined) {
      form.append('skip_translation', String(params.skip_translation));
    }
    if (params.manual_transcript) form.append('manual_transcript', params.manual_transcript);
    if (params.demo_scenario_id) form.append('demo_scenario_id', params.demo_scenario_id);
    if (params.audio_file) {
      const defaultExt = params.audio_file.type.includes('mp4')
        ? 'm4a'
        : params.audio_file.type.includes('ogg')
        ? 'ogg'
        : params.audio_file.type.includes('wav')
        ? 'wav'
        : 'webm';
      const fileName =
        params.audio_file instanceof File ? params.audio_file.name : `recording.${defaultExt}`;
      form.append('audio_file', params.audio_file, fileName);
    }

    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${API_BASE}/api/intake/transcribe`);
      xhr.timeout = REQUEST_TIMEOUT_MS;
      xhr.upload.onprogress = evt => {
        if (evt.lengthComputable && params.onUploadProgress) {
          params.onUploadProgress(Math.round((evt.loaded / evt.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText) as IntakeTranscribeResponse);
          } catch {
            reject(new ApiError('Invalid JSON response from transcription API', xhr.status));
          }
        } else {
          let detail = `Transcription request failed (${xhr.status})`;
          try {
            const parsed = JSON.parse(xhr.responseText);
            if (parsed?.detail) detail = String(parsed.detail);
          } catch {
            // ignore
          }
          reject(new ApiError(detail, xhr.status));
        }
      };
      xhr.ontimeout = () =>
        reject(new ApiError('Request timed out while waiting for speech/translation processing.', 408));
      xhr.onerror = () => reject(new ApiError('Network error uploading audio to backend', 0));
      xhr.send(form);
    });
  },

  translateIntake: (params: {
    text: string;
    patient_language_code: string;
    clinician_language_code: string;
    processing_mode?: ProcessingMode;
    input_source?: InputSource;
    raw_transcript?: string;
    asr_provider_used?: string;
    asr_model_id?: string | null;
    asr_mode?: 'live_model' | 'demo_fallback' | 'manual_input' | 'error';
    detected_language?: string | null;
    quality_status?: QualityStatus;
    quality_warnings?: string[];
    audio_diagnostics?: Record<string, unknown> | null;
    processing_time_ms?: number | null;
  }): Promise<IntakeTranscribeResponse> =>
    requestJson<IntakeTranscribeResponse>('/api/intake/translate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    }),

  createEncounter: (
    payload: {
      patient_name: string;
      age: number;
      gender: string;
      is_synthetic_demo: boolean;
      processing_mode: ProcessingMode;
      input_source?: InputSource;
      consent_given: boolean;
      audio_storage_consent: boolean;
      patient_language_code: string;
      clinician_language_code: string;
      raw_transcript: string;
      patient_corrected_transcript: string;
      patient_confirmed: boolean;
      asr_provider_used: string;
      asr_model_id?: string | null;
      asr_mode: 'live_model' | 'demo_fallback' | 'manual_input' | 'error';
      asr_confidence?: number | null;
      detected_language?: string | null;
      quality_status?: QualityStatus;
      quality_warnings?: string[];
      transcription_failed: boolean;
      translation_provider_used?: string;
      translation_model_id?: string | null;
      translation_failed?: boolean;
      audio_duration_seconds: number;
      audio_file_name?: string | null;
      structured_summary?: StructuredIntakeSummary;
      follow_up_questions?: string[];
    },
    audioFile?: Blob | File | null
  ) => {
    const form = new FormData();
    form.append('payload_json', JSON.stringify(payload));
    if (audioFile && payload.audio_storage_consent) {
      const fileName = audioFile instanceof File ? audioFile.name : 'patient_intake.webm';
      form.append('audio_file', audioFile, fileName);
    }
    return requestJson<Encounter>('/api/encounters', {
      method: 'POST',
      body: form,
    });
  },

  updateBridgeReview: (
    encounterId: string,
    payload: {
      clinician_language_code?: string;
      clinician_name?: string;
      clinician_notes?: string;
      translated_transcript?: string;
      structured_summary?: StructuredIntakeSummary;
      mark_reviewed: boolean;
    }
  ) =>
    requestJson<Encounter>(`/api/encounters/${encounterId}/bridge`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  saveAfterVisitInstructions: (
    encounterId: string,
    payload: {
      clinician_instructions_raw: string;
      medications_verbatim: string;
      follow_up_date: string;
      clinic_contact: string;
      approve_for_patient: boolean;
      clinician_name: string;
    }
  ) =>
    requestJson<Encounter>(`/api/encounters/${encounterId}/instructions`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  acknowledgeCare: (encounterId: string, status: 'understood' | 'needs_clarification') =>
    requestJson<Encounter>(`/api/encounters/${encounterId}/acknowledge`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    }),

  recordTeachBack: (encounterId: string, teach_back_transcript: string) =>
    requestJson<Encounter>(`/api/encounters/${encounterId}/teach-back`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ teach_back_transcript }),
    }),

  deleteEncounterAudio: (encounterId: string) =>
    requestJson<Encounter>(`/api/encounters/${encounterId}/audio`, {
      method: 'DELETE',
    }),

  deleteEncounter: (encounterId: string) =>
    requestJson<{ deleted: boolean; id: string }>(`/api/encounters/${encounterId}`, {
      method: 'DELETE',
    }),

  getMetrics: () => requestJson<OperationalMetrics>('/api/reports/metrics'),
};
