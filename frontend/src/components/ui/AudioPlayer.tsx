import React from 'react';
import { Volume2, Trash2 } from 'lucide-react';
import { Button } from './Button';

interface AudioPlayerProps {
  audioUrl?: string | null;
  audioConsent: boolean;
  onDeleteAudio?: () => void;
  emptyNotice?: string;
}

export const AudioPlayer: React.FC<AudioPlayerProps> = ({
  audioUrl,
  audioConsent,
  onDeleteAudio,
  emptyNotice,
}) => {
  return (
    <div className="p-3.5 rounded-lg bg-[#F5F7FA] border border-[#DCE3ED] space-y-2">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-[#172B4D] inline-flex items-center gap-1.5">
          <Volume2 className="w-3.5 h-3.5 text-[#2563EB]" />
          Original patient audio
        </span>
        {audioUrl && onDeleteAudio && (
          <Button variant="ghost" size="sm" onClick={onDeleteAudio} icon={<Trash2 className="w-3.5 h-3.5 text-[#B91C1C]" />}>
            <span className="text-[#B91C1C]">Delete audio</span>
          </Button>
        )}
      </div>

      {audioUrl ? (
        <audio controls src={audioUrl} className="w-full h-9" />
      ) : (
        <p className="text-xs text-[#64748B]">
          {emptyNotice ||
            (audioConsent
              ? 'Synthetic demonstration scenario — no binary audio file attached.'
              : 'Audio not retained per patient consent preference. Confirmed transcript preserved.')}
        </p>
      )}
    </div>
  );
};
