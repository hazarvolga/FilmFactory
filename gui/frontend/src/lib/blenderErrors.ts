import { ApiError } from '../api';

const SUNUCU_MESGUL = /GPU motoru (şu anda )?meşgul/;

export interface BlenderFailure {
  busy: boolean;
  message: string;
}

/** 409 from the Blender routes means another GPU job holds the lock; anything else is a plain error. */
export function describeBlenderError(err: unknown, fallback: string): BlenderFailure {
  if (err instanceof ApiError && err.status === 409) {
    // Sunucunun kendi meşgul iletisi zaten tam cümledir; olduğu gibi gösterilir.
    if (SUNUCU_MESGUL.test(err.message)) return { busy: true, message: err.message };
    return { busy: true, message: `GPU meşgul: ${err.message || 'başka bir GPU işi sürüyor'}. Bitince tekrar deneyin.` };
  }
  return { busy: false, message: err instanceof Error && err.message ? err.message : fallback };
}
