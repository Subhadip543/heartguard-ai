/**
 * Clinical reference interpretation and ML-tier mapping for Total Cholesterol
 * and Blood Glucose measurements (in mg/dL).
 *
 * The active 70K CVD ML model expects integer tiers:
 *   1 = Normal, 2 = Above Normal, 3 = Well Above Normal
 * Below-normal values are clinically flagged but NOT mapped to tier 1,
 * because the training dataset does not represent below-normal lab values.
 */

export const CHOLESTEROL_BOUNDS = { min: 40, max: 1000 };
export const GLUCOSE_BOUNDS = { min: 20, max: 1000 };

/**
 * Interpret Total Cholesterol (mg/dL) using NCEP ATP III / AHA thresholds.
 * @param {string|number} rawValue
 * @returns {{
 *   status: 'empty' | 'invalid' | 'below_normal' | 'valid',
 *   tier: 1 | 2 | 3 | null,
 *   categoryLabel: string | null,
 *   clinicalNote: string | null,
 *   error: string | null,
 * }}
 */
export function interpretCholesterol(rawValue) {
  const trimmed = String(rawValue ?? "").trim();
  if (!trimmed) {
    return {
      status: "empty",
      tier: null,
      categoryLabel: null,
      clinicalNote: null,
      error: "Enter total cholesterol in mg/dL.",
    };
  }

  const value = Number(trimmed);
  if (!Number.isFinite(value)) {
    return {
      status: "invalid",
      tier: null,
      categoryLabel: null,
      clinicalNote: null,
      error: "Enter a valid numeric total cholesterol value.",
    };
  }

  if (value < CHOLESTEROL_BOUNDS.min || value > CHOLESTEROL_BOUNDS.max) {
    return {
      status: "invalid",
      tier: null,
      categoryLabel: null,
      clinicalNote: null,
      error: `Total cholesterol must be between ${CHOLESTEROL_BOUNDS.min} and ${CHOLESTEROL_BOUNDS.max} mg/dL.`,
    };
  }

  if (value < 120) {
    return {
      status: "below_normal",
      tier: null,
      categoryLabel: "Below Normal",
      clinicalNote:
        "Below Normal (< 120 mg/dL). The active ML model only supports Normal, Above Normal, and Well Above Normal.",
      error:
        "Below-normal cholesterol (< 120 mg/dL) is outside the active ML model's supported range.",
    };
  }

  if (value < 200) {
    return {
      status: "valid",
      tier: 1,
      categoryLabel: "Normal",
      clinicalNote: "Desirable total cholesterol (120–199 mg/dL).",
      error: null,
    };
  }

  if (value < 240) {
    return {
      status: "valid",
      tier: 2,
      categoryLabel: "Above Normal",
      clinicalNote: "Borderline high total cholesterol (200–239 mg/dL).",
      error: null,
    };
  }

  return {
    status: "valid",
    tier: 3,
    categoryLabel: "Well Above Normal",
    clinicalNote: "High total cholesterol (≥ 240 mg/dL).",
    error: null,
  };
}

/**
 * Interpret Blood Glucose (mg/dL) using a single set of application-level reference thresholds.
 * @param {string|number} rawValue
 * @returns {{
 *   status: 'empty' | 'invalid' | 'below_normal' | 'valid',
 *   tier: 1 | 2 | 3 | null,
 *   categoryLabel: string | null,
 *   clinicalNote: string | null,
 *   error: string | null,
 * }}
 */
export function interpretGlucose(rawValue) {
  const trimmed = String(rawValue ?? "").trim();
  if (!trimmed) {
    return {
      status: "empty",
      tier: null,
      categoryLabel: null,
      clinicalNote: null,
      error: "Enter blood glucose in mg/dL.",
    };
  }

  const value = Number(trimmed);
  if (!Number.isFinite(value)) {
    return {
      status: "invalid",
      tier: null,
      categoryLabel: null,
      clinicalNote: null,
      error: "Enter a valid numeric blood glucose value.",
    };
  }

  if (value < GLUCOSE_BOUNDS.min || value > GLUCOSE_BOUNDS.max) {
    return {
      status: "invalid",
      tier: null,
      categoryLabel: null,
      clinicalNote: null,
      error: `Blood glucose must be between ${GLUCOSE_BOUNDS.min} and ${GLUCOSE_BOUNDS.max} mg/dL.`,
    };
  }

  if (value < 70) {
    return {
      status: "below_normal",
      tier: null,
      categoryLabel: "Below Normal",
      clinicalNote:
        "Below Normal (< 70 mg/dL). The active ML model only supports Normal, Above Normal, and Well Above Normal.",
      error:
        "Below-normal glucose (< 70 mg/dL) is outside the active ML model's supported range.",
    };
  }

  if (value <= 99) {
    return {
      status: "valid",
      tier: 1,
      categoryLabel: "Normal",
      clinicalNote: "Normal blood glucose (70–99 mg/dL).",
      error: null,
    };
  }

  if (value <= 125) {
    return {
      status: "valid",
      tier: 2,
      categoryLabel: "Above Normal",
      clinicalNote: "Elevated blood glucose (100–125 mg/dL).",
      error: null,
    };
  }

  return {
    status: "valid",
    tier: 3,
    categoryLabel: "Well Above Normal",
    clinicalNote: "High blood glucose (≥ 126 mg/dL).",
    error: null,
  };
}
