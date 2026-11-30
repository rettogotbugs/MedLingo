export interface ProviderBadgeMeta {
  label: string;
  tone: 'ml' | 'demo' | 'fallback' | 'neutral';
  isFallback: boolean;
  isNeuralMl: boolean;
}

export function getTranslationProviderMeta(
  providerUsed?: string | null,
  translationFailed?: boolean
): ProviderBadgeMeta {
  const provider = (providerUsed || '').trim();
  if (
    translationFailed ||
    provider === 'demo_fallback_no_model' ||
    provider === 'translation_unavailable' ||
    provider === 'nllb_200_unavailable' ||
    provider === 'nllb_200_unsupported_pair' ||
    provider === 'skipped_due_to_asr_failure' ||
    provider === 'empty_input'
  ) {
    return {
      label: 'Fallback only · Not an ML translation',
      tone: 'fallback',
      isFallback: true,
      isNeuralMl: false,
    };
  }
  if (provider === 'demo_phrase_engine') {
    return {
      label: 'Demo phrase table · Not neural ML',
      tone: 'demo',
      isFallback: true,
      isNeuralMl: false,
    };
  }
  if (provider.startsWith('nllb_200_local')) {
    return {
      label: 'Neural ML · Local NLLB-200',
      tone: 'ml',
      isFallback: false,
      isNeuralMl: true,
    };
  }
  if (provider === 'hinglish_hindi_normalizer' || provider === 'same_language_passthrough') {
    return {
      label:
        provider === 'hinglish_hindi_normalizer'
          ? 'Deterministic Hinglish→Hindi normalizer'
          : 'Same language (verbatim)',
      tone: 'neutral',
      isFallback: false,
      isNeuralMl: false,
    };
  }
  if (provider === 'pending_patient_review') {
    return {
      label: 'Awaiting transcript verification',
      tone: 'neutral',
      isFallback: false,
      isNeuralMl: false,
    };
  }
  return {
    label: provider || 'Unspecified provider',
    tone: 'neutral',
    isFallback: false,
    isNeuralMl: false,
  };
}

export function getBadgeClasses(tone: ProviderBadgeMeta['tone']): string {
  switch (tone) {
    case 'ml':
      return 'bg-[#EFF4FF] text-[#1D4ED8] border-[#BFDBFE]';
    case 'demo':
      return 'bg-[#FFFBEB] text-[#B45309] border-[#FDE68A]';
    case 'fallback':
      return 'bg-[#FEF2F2] text-[#B91C1C] border-[#FECACA]';
    default:
      return 'bg-[#F5F7FA] text-[#475569] border-[#DCE3ED]';
  }
}

export function formatAsrOrInputLabel(
  inputSource?: string | null,
  asrProvider?: string | null,
  asrModelId?: string | null
): string {
  if (inputSource === 'wispr_flow_text_field' || asrProvider === 'wispr_flow_text_field') {
    return 'Wispr Flow dictation (browser text field)';
  }
  if (inputSource === 'demo_scenario' || asrProvider === 'deterministic_demo_scenario') {
    return 'Preloaded synthetic demo scenario';
  }
  if (asrProvider === 'faster_whisper') {
    return `Local Whisper ASR (${asrModelId || 'faster-whisper'})`;
  }
  return asrProvider || inputSource || 'Manual text entry';
}
