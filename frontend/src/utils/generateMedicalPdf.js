/**
 * HeartGuard AI — Pure Client-Side PDF Summary Generator
 * Generates a single-page vector A4 PDF in either Patient View (plain-language)
 * or Developer View (full technical diagnostics).
 */

function toPdfAscii(str) {
  if (str === undefined || str === null) return "";
  return String(str)
    .replace(/[\u2013\u2014]/g, "-")
    .replace(/\u2192/g, "->")
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201C\u201D]/g, '"')
    .replace(/\u00B7/g, "|")
    .replace(/[^\x20-\x7E]/g, " ");
}

function escapePdfText(str) {
  return toPdfAscii(str)
    .replace(/\\/g, "\\\\")
    .replace(/\(/g, "\\(")
    .replace(/\)/g, "\\)");
}

function wrapTextLines(text, maxChars = 95, maxLines = 7) {
  const words = toPdfAscii(text).replace(/\s+/g, " ").trim().split(" ").filter(Boolean);
  const lines = [];
  let currentLine = "";
  for (const w of words) {
    if (!currentLine) {
      currentLine = w;
    } else if ((currentLine + " " + w).length <= maxChars) {
      currentLine = currentLine + " " + w;
    } else {
      lines.push(currentLine);
      currentLine = w;
      if (lines.length >= maxLines) break;
    }
  }
  if (currentLine && lines.length < maxLines) {
    lines.push(currentLine);
  }
  return lines;
}

function formatCvdCategoryPatient(value) {
  if (value === 1) return "Normal";
  if (value === 2) return "Above Normal";
  if (value === 3) return "Well Above Normal";
  return "Not provided";
}

function formatCvdCategoryDev(value) {
  if (value === 1) return "1 - Normal";
  if (value === 2) return "2 - Above Normal";
  if (value === 3) return "3 - Well Above Normal";
  return "Not provided";
}

function formatBinaryYesNo(value, plain = false) {
  if (value === 1) return plain ? "Yes" : "Yes (1)";
  if (value === 0) return plain ? "No" : "No (0)";
  return "Not provided";
}

const COMPACT_FLAG_TOKENS = {
  height_invalid: "ht",
  weight_invalid: "wt",
  sbp_invalid: "sbp",
  dbp_invalid: "dbp",
  bp_relationship_invalid: "bp_rel",
  any_measurement_imputed: "imputed",
};

function getActiveQualityFlagNames(qualityFlags) {
  if (!qualityFlags || typeof qualityFlags !== "object") {
    return [];
  }
  return Object.entries(qualityFlags)
    .filter(([, flagged]) => Boolean(flagged))
    .map(([key]) => key);
}

function formatQualityFlagsSummary(qualityFlags) {
  if (!qualityFlags || typeof qualityFlags !== "object") {
    return "Not reported";
  }
  const active = getActiveQualityFlagNames(qualityFlags);
  if (active.length === 0) {
    return "None (all inputs valid)";
  }
  return active
    .map((key) => COMPACT_FLAG_TOKENS[key] || key)
    .join(", ");
}

function buildPatientCvdParamList(parameters, featuresProcessed) {
  const bmi = featuresProcessed?.bmi;
  const bpText =
    parameters.ap_hi !== undefined &&
    parameters.ap_hi !== null &&
    parameters.ap_lo !== undefined &&
    parameters.ap_lo !== null
      ? `${parameters.ap_hi} / ${parameters.ap_lo} mmHg`
      : "Not provided";

  return [
    {
      label: "1. Age",
      val: parameters.age !== undefined && parameters.age !== null ? `${parameters.age} years` : "Not provided",
    },
    {
      label: "2. Gender",
      val: parameters.gender === 1 ? "Female" : parameters.gender === 2 ? "Male" : "Not provided",
    },
    {
      label: "3. Height",
      val: parameters.height !== undefined && parameters.height !== null ? `${parameters.height} cm` : "Not provided",
    },
    {
      label: "4. Weight",
      val: parameters.weight !== undefined && parameters.weight !== null ? `${parameters.weight} kg` : "Not provided",
    },
    {
      label: "5. Blood Pressure",
      val: bpText,
    },
    {
      label: "6. Body Mass Index",
      val: Number.isFinite(bmi) ? `${Number(bmi).toFixed(1)} kg/m2` : "Not calculated",
    },
    {
      label: "7. Cholesterol",
      val: formatCvdCategoryPatient(parameters.cholesterol),
    },
    {
      label: "8. Blood Glucose",
      val: formatCvdCategoryPatient(parameters.gluc),
    },
    {
      label: "9. Smoking Status",
      val: formatBinaryYesNo(parameters.smoke, true),
    },
    {
      label: "10. Alcohol Intake",
      val: formatBinaryYesNo(parameters.alco, true),
    },
    {
      label: "11. Physical Activity",
      val: parameters.active === 1 ? "Physically Active" : parameters.active === 0 ? "Low Activity" : "Not provided",
    },
    {
      label: "12. Report Type",
      val: "Informational Patient Summary",
    },
  ];
}

function buildDevCvdParamList(parameters, qualityFlags, featuresProcessed) {
  const imputed = Boolean(qualityFlags?.any_measurement_imputed);
  const missingLabel = imputed ? "Not provided (imputed)" : "Not provided";

  const bmi = featuresProcessed?.bmi;
  const pp = featuresProcessed?.pulse_pressure;
  const mapVal = featuresProcessed?.map;

  return [
    {
      label: "1. Age",
      val: parameters.age !== undefined && parameters.age !== null ? `${parameters.age} years` : "Not provided",
    },
    {
      label: "2. Gender",
      val: parameters.gender === 1 ? "Female (1)" : parameters.gender === 2 ? "Male (2)" : "Not provided",
    },
    {
      label: "3. Height (Raw)",
      val: parameters.height !== undefined && parameters.height !== null ? `${parameters.height} cm` : missingLabel,
    },
    {
      label: "4. Weight (Raw)",
      val: parameters.weight !== undefined && parameters.weight !== null ? `${parameters.weight} kg` : missingLabel,
    },
    {
      label: "5. Systolic BP (ap_hi)",
      val: parameters.ap_hi !== undefined && parameters.ap_hi !== null ? `${parameters.ap_hi} mmHg` : missingLabel,
    },
    {
      label: "6. Diastolic BP (ap_lo)",
      val: parameters.ap_lo !== undefined && parameters.ap_lo !== null ? `${parameters.ap_lo} mmHg` : missingLabel,
    },
    {
      label: "7. Cholesterol",
      val: formatCvdCategoryDev(parameters.cholesterol),
    },
    {
      label: "8. Glucose (gluc)",
      val: formatCvdCategoryDev(parameters.gluc),
    },
    {
      label: "9. Smoking",
      val: formatBinaryYesNo(parameters.smoke, false),
    },
    {
      label: "10. Alcohol Intake",
      val: formatBinaryYesNo(parameters.alco, false),
    },
    {
      label: "11. Physical Activity",
      val: formatBinaryYesNo(parameters.active, false),
    },
    {
      label: "12. Processed BMI",
      val: Number.isFinite(bmi) ? `${Number(bmi).toFixed(1)} kg/m2` : "N/A",
    },
    {
      label: "13. Processed PP / MAP",
      val: Number.isFinite(pp) && Number.isFinite(mapVal)
        ? `PP ${Math.round(pp)} / MAP ${Math.round(mapVal)} mmHg`
        : "N/A",
    },
    {
      label: "14. Quality Flags",
      val: formatQualityFlagsSummary(qualityFlags),
    },
  ];
}

function buildLegacyParamList(parameters) {
  return [
    { label: "1. Age", val: parameters.age ? `${parameters.age} years` : "Not provided" },
    { label: "2. Gender", val: parameters.sex === 1 ? "Male" : parameters.sex === 0 ? "Female" : "Not provided" },
    { label: "3. Chest Pain Type", val: parameters.cpLabel || "Not provided" },
    { label: "4. Blood Pressure", val: parameters.trestbps ? `${parameters.trestbps} mmHg` : "Not provided" },
    { label: "5. Cholesterol", val: parameters.chol ? `${parameters.chol} mg/dL` : "Not provided" },
    { label: "6. Blood Sugar", val: parameters.fbsLabel || "Not provided" },
    { label: "7. Resting ECG", val: parameters.restecgLabel || "Not provided" },
    { label: "8. Max Heart Rate", val: parameters.thalach ? `${parameters.thalach} bpm` : "Not provided" },
    { label: "9. Exercise Angina", val: parameters.exangLabel || "Not provided" },
    {
      label: "10. ST Depression",
      val: parameters.oldpeak !== undefined && parameters.oldpeak !== null ? `${parameters.oldpeak}` : "Not provided",
    },
    { label: "11. ST Segment Slope", val: parameters.slopeLabel || "Not provided" },
    {
      label: "12. Major Vessels",
      val: parameters.ca !== undefined && parameters.ca !== null && parameters.ca !== "" ? `${parameters.ca}` : "Not provided",
    },
    { label: "13. Thalassemia", val: parameters.thalLabel || "Not provided" },
    { label: "14. Record Scope", val: "Archived Historical Record" },
  ];
}

export function generateMedicalPdf({
  schemaType,
  viewMode = "patient",
  patientName = "Guest User",
  assessmentId = "N/A",
  dateString = new Date().toLocaleString("en-IN"),
  modelName = "cardiovascular_screening",
  modelVersion = "1.0.0",
  modelSha256 = "",
  prediction = 0,
  probability = 0,
  threshold = 0.5,
  parameters = {},
  qualityFlags = null,
  featuresProcessed = null,
  disclaimer = "",
  explanation = "",
}) {
  const isCvd =
    schemaType === "cvd" ||
    (schemaType !== "legacy" &&
      (parameters?.cholesterol !== undefined ||
        parameters?.ap_hi !== undefined ||
        Boolean(qualityFlags)));

  const isDev = viewMode === "developer";
  const isPositive = prediction === 1;
  const probPercent = (Number(probability || 0) * 100).toFixed(2);
  const threshPercent = (Number(threshold ?? 0.5) * 100).toFixed(0);
  const resolvedIdLabel =
    assessmentId && assessmentId !== "N/A" && assessmentId !== "Guest / Unsaved"
      ? `#${assessmentId}`
      : "Guest Run";

  const streamCommands = [];
  const add = (cmd) => streamCommands.push(cmd);

  // Top header banner (Teal brand bar)
  add("0.05 0.58 0.53 rg");
  add("40 790 515 28 re f");

  add(
    isDev
      ? "BT /F2 13.5 Tf 1 1 1 rg 50 800 Td (HEARTGUARD AI  -  TECHNICAL ASSESSMENT DIAGNOSTICS) Tj ET"
      : "BT /F2 13.5 Tf 1 1 1 rg 50 800 Td (HEARTGUARD AI  -  HEART HEALTH ASSESSMENT SUMMARY) Tj ET"
  );

  // Subheader banner
  add("0.04 0.45 0.41 rg");
  add("40 770 515 20 re f");
  add(
    isDev
      ? "BT /F1 9 Tf 1 1 1 rg 50 776 Td (Developer Diagnostics Report  |  Model Telemetry & Validation Audit) Tj ET"
      : "BT /F1 9 Tf 1 1 1 rg 50 776 Td (Informational Heart Health Screening Summary  |  Not a Medical Diagnosis) Tj ET"
  );

  // Metadata Card Background
  add("0.96 0.97 0.98 rg 0.85 0.88 0.91 RG 1 w");
  add("40 686 515 74 re B");

  add("BT /F2 9 Tf 0.1 0.15 0.2 rg 52 744 Td (Name / Profile:) Tj ET");
  add(`BT /F1 9 Tf 0.2 0.25 0.3 rg 132 744 Td (${escapePdfText(patientName)}) Tj ET`);

  add("BT /F2 9 Tf 0.1 0.15 0.2 rg 292 744 Td (Report Reference:) Tj ET");
  add(`BT /F1 9 Tf 0.2 0.25 0.3 rg 382 744 Td (${escapePdfText(resolvedIdLabel)}) Tj ET`);

  add("BT /F2 9 Tf 0.1 0.15 0.2 rg 52 725 Td (Date & Time:) Tj ET");
  add(`BT /F1 9 Tf 0.2 0.25 0.3 rg 132 725 Td (${escapePdfText(dateString)}) Tj ET`);

  if (isDev) {
    add("BT /F2 9 Tf 0.1 0.15 0.2 rg 292 725 Td (Engine / Model:) Tj ET");
    const modelDisplay = modelVersion ? `${modelName} v${modelVersion}` : modelName;
    const modelLines = wrapTextLines(modelDisplay, 36, 2);
    for (let mIdx = 0; mIdx < modelLines.length; mIdx++) {
      const yModel = 725 - mIdx * 11;
      add(`BT /F1 8.2 Tf 0.2 0.25 0.3 rg 382 ${yModel} Td (${escapePdfText(modelLines[mIdx])}) Tj ET`);
    }

    add("BT /F2 9 Tf 0.1 0.15 0.2 rg 52 696 Td (Threshold:) Tj ET");
    add(`BT /F1 9 Tf 0.2 0.25 0.3 rg 132 696 Td (${threshPercent}% Decision Boundary) Tj ET`);

    add("BT /F2 9 Tf 0.1 0.15 0.2 rg 292 696 Td (Model SHA-256:) Tj ET");
    const shaDisplay = modelSha256
      ? `${String(modelSha256).slice(0, 16)}...`
      : "Not Recorded";
    add(`BT /F1 9 Tf 0.05 0.58 0.53 rg 382 696 Td (${escapePdfText(shaDisplay)}) Tj ET`);
  } else {
    add("BT /F2 9 Tf 0.1 0.15 0.2 rg 292 725 Td (Assessment Type:) Tj ET");
    add("BT /F1 9 Tf 0.2 0.25 0.3 rg 382 725 Td (Heart Health Assessment) Tj ET");

    add("BT /F2 9 Tf 0.1 0.15 0.2 rg 52 696 Td (Purpose:) Tj ET");
    add("BT /F1 9 Tf 0.2 0.25 0.3 rg 132 696 Td (Wellness & Screening Guidance (Discuss with a Doctor)) Tj ET");
  }

  // Result Callout Box
  const resultBg = isPositive
    ? "0.99 0.92 0.92 rg 0.92 0.3 0.3 RG"
    : "0.92 0.98 0.95 rg 0.15 0.68 0.37 RG";
  add(`${resultBg} 1.5 w`);
  add("40 615 515 62 re B");

  const resultTitle = isDev
    ? isPositive
      ? "MODEL OUTPUT: PREDICTED CLASS 1 (Above Decision Threshold)"
      : "MODEL OUTPUT: PREDICTED CLASS 0 (Below Decision Threshold)"
    : isPositive
    ? "ASSESSMENT RESULT: HIGHER CARDIOVASCULAR RISK PATTERN INDICATED"
    : "ASSESSMENT RESULT: LOWER CARDIOVASCULAR RISK PATTERN INDICATED";
  const resultTitleColor = isPositive ? "0.8 0.15 0.15 rg" : "0.08 0.5 0.25 rg";

  add(`BT /F2 11 Tf ${resultTitleColor} 55 656 Td (${escapePdfText(resultTitle)}) Tj ET`);
  if (isDev) {
    add(
      `BT /F1 9.5 Tf 0.15 0.2 0.25 rg 55 640 Td (Model Probability: ${probPercent}%   |   Threshold: ${threshPercent}%   |   Predicted Class: ${isPositive ? "1" : "0"}) Tj ET`
    );
    add(
      "BT /F1 8.5 Tf 0.35 0.4 0.45 rg 55 626 Td (Notice: Research prototype model telemetry for technical verification; not a clinical diagnosis.) Tj ET"
    );
  } else {
    add(
      `BT /F1 9.5 Tf 0.15 0.2 0.25 rg 55 640 Td (${escapePdfText(
        isPositive
          ? "Your submitted measurements align with patterns worth discussing with a healthcare professional."
          : "Your submitted measurements suggest lower cardiovascular risk patterns. Maintain healthy habits."
      )}) Tj ET`
    );
    add(
      "BT /F1 8.5 Tf 0.35 0.4 0.45 rg 55 626 Td (Informational screening summary only. Always consult a qualified physician for medical advice.) Tj ET"
    );
  }

  // Section Heading: Inputs
  add("0.05 0.58 0.53 rg");
  add("40 592 515 16 re f");
  add(
    isDev
      ? "BT /F2 9 Tf 1 1 1 rg 48 596 Td (RAW INPUTS, PROCESSED MODEL FEATURES & VALIDATION AUDIT) Tj ET"
      : "BT /F2 9 Tf 1 1 1 rg 48 596 Td (SUBMITTED HEALTH INFORMATION) Tj ET"
  );

  // 2-Column Table Bounding Box
  add("0.98 0.99 1.0 rg 0.85 0.88 0.91 RG 1 w");
  add("40 376 515 212 re B");

  add("0.88 0.90 0.93 RG 0.5 w");
  add("297 376 m 297 588 l S");

  const paramList = isCvd
    ? isDev
      ? buildDevCvdParamList(parameters, qualityFlags, featuresProcessed)
      : buildPatientCvdParamList(parameters, featuresProcessed)
    : buildLegacyParamList(parameters);

  for (let i = 0; i < 7; i++) {
    const yRow = 574 - i * 28;
    if (i > 0) {
      add(`40 ${yRow + 14} m 555 ${yRow + 14} l S`);
    }

    const leftItem = paramList[i * 2];
    if (leftItem) {
      add(`BT /F2 8.5 Tf 0.25 0.3 0.35 rg 48 ${yRow + 2} Td (${escapePdfText(leftItem.label)}:) Tj ET`);
      add(`BT /F1 8.5 Tf 0.1 0.1 0.1 rg 165 ${yRow + 2} Td (${escapePdfText(leftItem.val)}) Tj ET`);
    }

    const rightItem = paramList[i * 2 + 1];
    if (rightItem) {
      add(`BT /F2 8.5 Tf 0.25 0.3 0.35 rg 305 ${yRow + 2} Td (${escapePdfText(rightItem.label)}:) Tj ET`);
      add(`BT /F1 8.5 Tf 0.1 0.1 0.1 rg 425 ${yRow + 2} Td (${escapePdfText(rightItem.val)}) Tj ET`);
    }
  }

  // Section Heading: Plain-Language Summary
  add("0.05 0.58 0.53 rg");
  add("40 354 515 16 re f");
  add(
    isDev
      ? "BT /F2 9 Tf 1 1 1 rg 48 358 Td (DIAGNOSTIC INTERPRETATION & PIPELINE AUDIT) Tj ET"
      : "BT /F2 9 Tf 1 1 1 rg 48 358 Td (WHAT THIS MEANS & RECOMMENDED NEXT STEPS) Tj ET"
  );

  add("0.97 0.98 0.99 rg 0.85 0.88 0.91 RG 1 w");
  add("40 216 515 134 re B");

  const activeFlagNames = getActiveQualityFlagNames(qualityFlags);
  const fullFlagsText =
    activeFlagNames.length > 0
      ? activeFlagNames.join(", ")
      : qualityFlags && typeof qualityFlags === "object"
      ? "None (all inputs valid)"
      : "Not reported";

  const defaultSummary = isDev
    ? `Model (${modelName}${modelVersion ? ` v${modelVersion}` : ""}) computed probability ${probPercent}% and assigned class ${isPositive ? "1" : "0"} at the ${threshPercent}% decision threshold.${
        qualityFlags?.any_measurement_imputed
          ? " One or more measurements triggered validation imputation in features_processed."
          : " All submitted physical measurements passed input quality validation."
      }`
    : isPositive
    ? "Your assessment suggests higher cardiovascular risk patterns based on the health readings entered. Consider sharing this report with a licensed doctor to review blood pressure, cholesterol, blood glucose, and personalized preventive steps."
    : "Your assessment suggests lower cardiovascular risk patterns based on the health readings entered. Continue regular physical activity, balanced low-sodium meals, avoiding tobacco, and periodic checkups with a clinician.";

  const summaryLines = wrapTextLines(
    explanation || defaultSummary,
    95,
    isDev ? 5 : 7
  );

  for (let idx = 0; idx < summaryLines.length; idx++) {
    const yLine = 335 - idx * 14.5;
    add(`BT /F1 8.5 Tf 0.15 0.2 0.25 rg 50 ${yLine} Td (${escapePdfText(summaryLines[idx])}) Tj ET`);
  }

  if (isDev && (isCvd || modelSha256)) {
    add("0.85 0.88 0.91 RG 0.5 w");
    add("48 264 m 547 264 l S");
    const shaAuditText = `Model SHA-256: ${modelSha256 || "Not recorded"}`;
    add(`BT /F2 7.5 Tf 0.2 0.25 0.3 rg 50 250 Td (${escapePdfText(shaAuditText)}) Tj ET`);

    if (isCvd) {
      const flagAuditLines = wrapTextLines(`Quality Flags: ${fullFlagsText}`, 106, 2);
      for (let fIdx = 0; fIdx < flagAuditLines.length; fIdx++) {
        const yFlag = 236 - fIdx * 12;
        add(`BT /F1 7.5 Tf 0.2 0.25 0.3 rg 50 ${yFlag} Td (${escapePdfText(flagAuditLines[fIdx])}) Tj ET`);
      }
    }
  }

  // Section Heading: Official Disclaimer
  add("0.85 0.2 0.2 rg");
  add("40 194 515 16 re f");
  add("BT /F2 8.5 Tf 1 1 1 rg 48 198 Td (IMPORTANT MEDICAL DISCLAIMER - NOT A DIAGNOSIS) Tj ET");

  add("0.99 0.95 0.95 rg 0.9 0.7 0.7 RG 1 w");
  add("40 70 515 120 re B");

  const primaryDisclaimerText = disclaimer
    ? `1. ${disclaimer}`
    : "1. This HeartGuard AI report is an automated informational screening summary and NOT a medical diagnosis.";

  const baseDisclaimerLines = wrapTextLines(primaryDisclaimerText, 108, 5);
  const additionalDisclaimerItems = [
    "2. Never start, stop, or alter prescribed medications or medical care based on automated scores.",
    "3. Always consult a qualified physician for cardiovascular symptoms, laboratory testing, or health guidance.",
    "4. If anyone experiences chest pain, breathlessness, or dizziness, seek emergency medical care immediately.",
  ];

  const disclaimerLines = [
    ...baseDisclaimerLines,
    ...additionalDisclaimerItems.flatMap((line) => wrapTextLines(line, 108, 2)),
  ].slice(0, 8);

  for (let idx = 0; idx < disclaimerLines.length; idx++) {
    const yLine = 176 - idx * 13.8;
    add(`BT /F1 7.5 Tf 0.2 0.1 0.1 rg 48 ${yLine} Td (${escapePdfText(disclaimerLines[idx])}) Tj ET`);
  }

  // Footer
  add("BT /F1 8 Tf 0.4 0.45 0.5 rg 40 46 Td (HeartGuard AI  |  Heart Health Assessment Report) Tj ET");
  add("BT /F2 8 Tf 0.4 0.45 0.5 rg 440 46 Td (Page 1 of 1  |  Informational) Tj ET");

  const streamContent = streamCommands.join("\n");
  const streamLength = new TextEncoder().encode(streamContent).length;

  const objects = [];
  objects[1] = "<< /Type /Catalog /Pages 2 0 R >>";
  objects[2] = "<< /Type /Pages /Kids [3 0 R] /Count 1 >>";
  objects[3] =
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.28 841.89] /Contents 4 0 R /Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>";
  objects[4] = `<< /Length ${streamLength} >>\nstream\n${streamContent}\nendstream`;
  objects[5] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>";
  objects[6] = "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>";

  let pdf = "%PDF-1.4\n";
  let offset = pdf.length;
  const xref = [0];

  for (let i = 1; i <= 6; i++) {
    xref[i] = offset;
    const objStr = `${i} 0 obj\n${objects[i]}\nendobj\n`;
    pdf += objStr;
    offset += objStr.length;
  }

  const startXref = offset;
  pdf += "xref\n0 7\n0000000000 65535 f \n";
  for (let i = 1; i <= 6; i++) {
    const padded = String(xref[i]).padStart(10, "0");
    pdf += `${padded} 00000 n \n`;
  }

  pdf += `trailer\n<< /Size 7 /Root 1 0 R >>\nstartxref\n${startXref}\n%%EOF\n`;

  return pdf;
}

export function downloadMedicalPdfReport(reportData) {
  const pdfString = generateMedicalPdf(reportData);
  const blob = new Blob([pdfString], { type: "application/pdf" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  const safeId = reportData.assessmentId
    ? String(reportData.assessmentId).replace(/[^a-zA-Z0-9_-]/g, "")
    : "report";
  link.download = `HeartGuard_Assessment_${safeId || "report"}.pdf`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
