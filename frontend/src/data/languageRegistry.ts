import { ClinicRegionPreset, LanguageCapability } from '../types/medlingo';

export const CLINICAL_SAFETY_DISCLAIMER =
  'MedLingo assists with multilingual communication and patient information organisation. It does not diagnose conditions or replace professional medical judgement.';

export const FALLBACK_REGIONS: ClinicRegionPreset[] = [
  {
    id: 'assam_northeast',
    name: 'Northeast India (Assam & Neighbouring States)',
    description: 'Prioritizes Assamese, Bengali, Bodo, Manipuri, Hindi, and English.',
    priority_languages: ['as', 'bn', 'hi', 'hinglish', 'en', 'brx', 'mni'],
  },
];

export const FALLBACK_LANGUAGES: LanguageCapability[] = [
  {
    code: 'as',
    name: 'Assamese',
    native_name: 'অসমীয়া',
    script: 'Bengali-Assamese',
    category: 'priority_india',
    region_tags: ['assam_northeast'],
    direction: 'ltr',
    asr_available: true,
    translation_available: true,
    tts_available: true,
    supported_directions: ['as->en', 'en->as', 'as->hi'],
    tested: true,
    experimental: false,
    capability_tier: 'verified_demo',
    asr_model_note: 'Verified Demo Pipeline + AI4Bharat IndicConformer adapter',
    translation_model_note: 'Verified Clinical Phrase Engine + IndicTrans2 adapter',
    tts_model_note: 'Web Speech API / text fallback',
  },
  {
    code: 'hi',
    name: 'Hindi',
    native_name: 'हिन्दी',
    script: 'Devanagari',
    category: 'priority_india',
    region_tags: ['assam_northeast', 'north_india'],
    direction: 'ltr',
    asr_available: true,
    translation_available: true,
    tts_available: true,
    supported_directions: ['hi->en', 'en->hi', 'bn->hi'],
    tested: true,
    experimental: false,
    capability_tier: 'verified_demo',
    asr_model_note: 'Verified Demo Pipeline + Whisper / IndicConformer adapter',
    translation_model_note: 'Verified Clinical Phrase Engine + IndicTrans2 adapter',
    tts_model_note: 'Web Speech API (hi-IN)',
  },
  {
    code: 'hinglish',
    name: 'Hinglish',
    native_name: 'Hinglish (Hindi + English)',
    script: 'Latin / Mixed',
    category: 'indian_mixed',
    region_tags: ['assam_northeast', 'north_india', 'east_india'],
    direction: 'ltr',
    asr_available: true,
    translation_available: true,
    tts_available: true,
    supported_directions: ['hinglish->en', 'hinglish->hi'],
    tested: true,
    experimental: false,
    capability_tier: 'verified_demo',
    asr_model_note: 'Wispr Flow text field primary',
    translation_model_note: 'Clinical Hinglish normalizer + NLLB-200',
    tts_model_note: 'Web Speech API (hi-IN / en-IN)',
  },
  {
    code: 'bn',
    name: 'Bengali',
    native_name: 'বাংলা',
    script: 'Bengali-Assamese',
    category: 'priority_india',
    region_tags: ['assam_northeast', 'east_india'],
    direction: 'ltr',
    asr_available: true,
    translation_available: true,
    tts_available: true,
    supported_directions: ['bn->hi', 'bn->en', 'en->bn'],
    tested: true,
    experimental: false,
    capability_tier: 'verified_demo',
    asr_model_note: 'Verified Demo Pipeline + IndicConformer adapter',
    translation_model_note: 'Verified Clinical Phrase Engine + IndicTrans2 adapter',
    tts_model_note: 'Web Speech API (bn-IN)',
  },
  {
    code: 'en',
    name: 'English',
    native_name: 'English (India)',
    script: 'Latin',
    category: 'priority_india',
    region_tags: ['assam_northeast', 'north_india', 'south_india', 'east_india', 'west_india'],
    direction: 'ltr',
    asr_available: true,
    translation_available: true,
    tts_available: true,
    supported_directions: ['en->as', 'en->hi', 'en->bn'],
    tested: true,
    experimental: false,
    capability_tier: 'verified_demo',
    asr_model_note: 'Whisper / Web Speech API / Manual Transcript',
    translation_model_note: 'Verified Clinical Bridge Engine',
    tts_model_note: 'Web Speech API (en-IN)',
  },
];

export function sortLanguagesByRegion(
  languages: LanguageCapability[],
  region?: ClinicRegionPreset
): LanguageCapability[] {
  if (!region) return languages;
  const priorityMap = new Map(region.priority_languages.map((code, idx) => [code, idx]));
  return [...languages].sort((a, b) => {
    const aIdx = priorityMap.has(a.code) ? priorityMap.get(a.code)! : 999;
    const bIdx = priorityMap.has(b.code) ? priorityMap.get(b.code)! : 999;
    if (aIdx !== bIdx) return aIdx - bIdx;
    return a.name.localeCompare(b.name);
  });
}

export function getCapabilityBadge(lang: LanguageCapability): {
  label: string;
  classes: string;
} {
  if (lang.capability_tier === 'verified_demo') {
    return {
      label: 'Verified demo',
      classes: 'bg-[#EFF4FF] text-[#2563EB] border-[#BFDBFE]',
    };
  }
  if (lang.capability_tier === 'experimental') {
    return {
      label: 'Experimental',
      classes: 'bg-[#FEF3C7] text-[#B45309] border-[#FDE68A]',
    };
  }
  return {
    label: 'Manual assist',
    classes: 'bg-[#F5F7FA] text-[#64748B] border-[#DCE3ED]',
  };
}
