/** Device-only preferences (onboarding picks, voice language,
 * experience level). There is no preference endpoint yet, so these are
 * honestly saved on this device only — never login tokens. */
export type ExperienceLevel = "student" | "non-expert" | "intermediate";

const KEYS = {
  voiceLanguage: "siftly-voice-language",
  experience: "siftly-experience",
  onboardingDone: "siftly-onboarding-done",
} as const;

function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // Private mode: the preference simply does not persist.
  }
}

export function getVoiceLanguage(): "en" | "ur" {
  return read(KEYS.voiceLanguage) === "ur" ? "ur" : "en";
}

export function setVoiceLanguage(language: "en" | "ur"): void {
  write(KEYS.voiceLanguage, language);
}

export function getExperienceLevel(): ExperienceLevel | null {
  const value = read(KEYS.experience);
  return value === "student" || value === "non-expert" || value === "intermediate" ? value : null;
}

export function setExperienceLevel(level: ExperienceLevel): void {
  write(KEYS.experience, level);
}

export function isOnboardingDone(): boolean {
  return read(KEYS.onboardingDone) === "true";
}

export function markOnboardingDone(): void {
  write(KEYS.onboardingDone, "true");
}

/** Resume point for an unfinished onboarding run (device only).
 * Stored under the pinned onboarding key as "step-N" until done. */
export function getOnboardingStep(): number {
  const value = read(KEYS.onboardingDone);
  return value === "step-2" ? 2 : value === "step-3" ? 3 : 1;
}

export function setOnboardingStep(step: number): void {
  if (!isOnboardingDone()) write(KEYS.onboardingDone, `step-${step}`);
}

export function clearOnboardingStep(): void {
  if (!isOnboardingDone()) {
    try {
      window.localStorage.removeItem(KEYS.onboardingDone);
    } catch {
      // Private mode: nothing was persisted.
    }
  }
}
