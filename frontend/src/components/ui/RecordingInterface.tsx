import React from 'react';
import { Mic, Pause, Play, Square, Upload, RotateCcw, AlertCircle } from 'lucide-react';
import { Button } from './Button';

interface RecordingInterfaceProps {
  languageLabel: string;
  isRecording: boolean;
  isPaused?: boolean;
  durationSeconds: number;
  waveformBars: number[];
  permissionError?: string | null;
  hasAudioReady: boolean;
  uploadedFileName?: string | null;
  onStart: () => void;
  onPause?: () => void;
  onResume?: () => void;
  onStop: () => void;
  onReset: () => void;
  onUploadFile: (file: File | null) => void;
}

export const RecordingInterface: React.FC<RecordingInterfaceProps> = ({
  languageLabel,
  isRecording,
  isPaused = false,
  durationSeconds,
  waveformBars,
  permissionError,
  hasAudioReady,
  uploadedFileName,
  onStart,
  onPause,
  onResume,
  onStop,
  onReset,
  onUploadFile,
}) => {
  const formatTime = (sec: number) => {
    const m = Math.floor(sec / 60).toString().padStart(2, '0');
    const s = (sec % 60).toString().padStart(2, '0');
    return `${m}:${s}`;
  };

  return (
    <div className="space-y-4">
      {permissionError && (
        <div className="p-3.5 rounded-lg bg-[#FFFBEB] border border-[#FDE68A] flex items-start gap-2.5 text-xs text-[#B45309]">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Microphone access unavailable</p>
            <p className="mt-0.5">{permissionError}</p>
          </div>
        </div>
      )}

      {/* Practical Clinical Voice Recorder Panel */}
      <div className="bg-[#F5F7FA] border border-[#DCE3ED] rounded-xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span
              className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                isRecording
                  ? isPaused
                    ? 'bg-[#B45309]'
                    : 'bg-[#B91C1C] animate-pulse'
                  : hasAudioReady
                  ? 'bg-[#15803D]'
                  : 'bg-[#64748B]'
              }`}
            />
            <div>
              <p className="text-sm font-semibold text-[#172B4D]">
                {isRecording
                  ? isPaused
                    ? 'Recording paused'
                    : 'Recording live voice input'
                  : hasAudioReady
                  ? uploadedFileName
                    ? `Uploaded audio: ${uploadedFileName}`
                    : 'Voice recording captured'
                  : 'Ready to record patient voice'}
              </p>
              <p className="text-xs text-[#64748B]">
                Language: <span className="font-medium text-[#172B4D]">{languageLabel}</span>
              </p>
            </div>
          </div>

          <div className="px-3 py-1 rounded-lg bg-white border border-[#DCE3ED] font-mono text-sm font-semibold text-[#172B4D] self-start sm:self-auto">
            {formatTime(durationSeconds)}
          </div>
        </div>

        {/* Restrained Acoustic Level Strip */}
        <div
          className="bg-white border border-[#DCE3ED] rounded-lg px-3 py-3 h-14 flex items-end justify-between gap-1"
          aria-hidden="true"
        >
          {waveformBars.map((val, idx) => (
            <div
              key={idx}
              style={{
                height: `${isRecording && !isPaused ? Math.max(16, val) : 14}%`,
                transition: 'height 120ms ease',
              }}
              className={`flex-1 rounded-sm ${
                isRecording && !isPaused ? 'bg-[#2563EB]' : 'bg-[#DCE3ED]'
              }`}
            />
          ))}
        </div>

        {/* Practical Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          {!isRecording ? (
            <Button
              type="button"
              size="lg"
              onClick={onStart}
              icon={<Mic className="w-4 h-4" />}
            >
              {hasAudioReady ? 'Record new clip' : 'Start microphone recording'}
            </Button>
          ) : (
            <>
              <Button
                type="button"
                variant="danger"
                size="lg"
                onClick={onStop}
                icon={<Square className="w-4 h-4" />}
              >
                Stop recording
              </Button>
              {onPause && onResume && (
                <Button
                  type="button"
                  variant="secondary"
                  size="lg"
                  onClick={isPaused ? onResume : onPause}
                  icon={isPaused ? <Play className="w-4 h-4" /> : <Pause className="w-4 h-4" />}
                >
                  {isPaused ? 'Resume' : 'Pause'}
                </Button>
              )}
            </>
          )}

          {!isRecording && hasAudioReady && (
            <Button
              type="button"
              variant="secondary"
              size="lg"
              onClick={onReset}
              icon={<RotateCcw className="w-4 h-4" />}
            >
              Clear
            </Button>
          )}

          <label className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[44px] rounded-lg bg-white border border-[#DCE3ED] hover:bg-[#EFF4FF] text-sm font-medium text-[#172B4D] cursor-pointer transition-colors">
            <Upload className="w-4 h-4 text-[#2563EB]" />
            <span>Upload audio file</span>
            <input
              type="file"
              accept="audio/*"
              className="hidden"
              onChange={e => onUploadFile(e.target.files?.[0] || null)}
            />
          </label>
        </div>
      </div>
    </div>
  );
};
