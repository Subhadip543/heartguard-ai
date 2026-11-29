import { useEffect, useRef, useState } from "react";
import {
  HeartPulse,
  Activity,
  Info,
  RotateCcw,
  ChevronRight
} from "lucide-react";

import { useTheme } from "../context/useTheme";
import { getRippleProps } from "../utils/ripple";
import { animateRegionFeedback } from "../utils/gsapAnimations";
import "./HeartExplorer.css";

const translations = {
  English: {
    eyebrow: "EXPLORE THE HUMAN HEART",
    title: "Interactive Heart Explorer",
    intro: "Tap or click any anatomical region on the heart diagram or selector chips to see how chambers, valves, and coronary arteries work together.",
    anatomy: "ANATOMICAL HEART MAP",
    educational: "INTERACTIVE DIAGRAM",
    heartbeat: "Click any region on the heart",
    oxygenPoor: "Oxygen-poor blood",
    oxygenRich: "Oxygen-rich blood",
    valvesArteries: "Valves & coronary arteries",
    guide: "HEART ANATOMY GUIDE",
    selected: "SELECTED REGION",
    whatIs: "What is it?",
    whatDoes: "What does it do?",
    didYouKnow: "Did you know?",
    exploreAnother: "Select a region",
    reset: "Reset selection",
    disclaimer: "This interactive anatomical diagram is for health education only and does not diagnose medical conditions.",
    regions: {
      rightAtrium: {
        name: "Right Atrium",
        subtitle: "Upper right receiving chamber",
        description: "The right atrium receives oxygen-poor blood returning from the body through the superior and inferior vena cava.",
        function: "It passes deoxygenated blood through the tricuspid valve into the right ventricle.",
        fact: "Natural pacemaker signals originate in the sinoatrial (SA) node inside the right atrium."
      },
      leftAtrium: {
        name: "Left Atrium",
        subtitle: "Upper left receiving chamber",
        description: "The left atrium receives oxygen-rich blood returning from the lungs through the pulmonary veins.",
        function: "It directs oxygenated blood through the mitral valve into the left ventricle.",
        fact: "Atrial contraction helps top off the ventricles just before they pump."
      },
      rightVentricle: {
        name: "Right Ventricle",
        subtitle: "Lower right pumping chamber",
        description: "The right ventricle receives oxygen-poor blood from the right atrium and pumps it toward the lungs.",
        function: "It propels blood through the pulmonary valve into the pulmonary artery for gas exchange.",
        fact: "Because the lungs are nearby, the right ventricle operates at lower pressure than the left ventricle."
      },
      leftVentricle: {
        name: "Left Ventricle",
        subtitle: "Lower left systemic chamber",
        description: "The left ventricle is the heart's thickest muscular chamber, pumping oxygen-rich blood into the aorta.",
        function: "It generates systemic blood pressure to circulate oxygen and nutrients to every organ.",
        fact: "Its muscular wall is roughly three times thicker than the right ventricle wall."
      },
      coronary: {
        name: "Coronary Arteries",
        subtitle: "Myocardial oxygen supply",
        description: "The coronary arteries branch off the aorta to wrap across the heart's muscular wall.",
        function: "They continuously nourish the heart muscle itself so it can pump non-stop.",
        fact: "Plaque buildup inside coronary arteries causes coronary artery disease (CAD)."
      },
      valves: {
        name: "Heart Valves",
        subtitle: "One-way flow control",
        description: "Four valves—tricuspid, pulmonary, mitral, and aortic—separate the chambers and major vessels.",
        function: "They open and shut smoothly with each beat to keep blood moving in a single direction.",
        fact: "The familiar 'lub-dub' sound comes from heart valves closing cleanly."
      }
    },
    regionLabels: {
      rightAtrium: "Right atrium",
      leftAtrium: "Left atrium",
      rightVentricle: "Right ventricle",
      leftVentricle: "Left ventricle",
      coronary: "Coronary arteries",
      valves: "Heart valves"
    }
  },

  Bengali: {
    eyebrow: "মানব হৃদপিণ্ড সম্পর্কে জানুন",
    title: "ইন্টারঅ্যাকটিভ হার্ট এক্সপ্লোরার",
    intro: "হৃদপিণ্ডের চারটি প্রকোষ্ঠ, ভালভ এবং করোনারি ধমনী সম্পর্কে জানতে ডায়াগ্রাম বা বোতামে ট্যাপ করুন।",
    anatomy: "হৃদপিণ্ডের গঠন মানচিত্র",
    educational: "ইন্টারঅ্যাকটিভ ডায়াগ্রাম",
    heartbeat: "যেকোনো অংশে ট্যাপ করুন",
    oxygenPoor: "অক্সিজেন-স্বল্প রক্ত",
    oxygenRich: "অক্সিজেন-সমৃদ্ধ রক্ত",
    valvesArteries: "ভালভ ও করোনারি ধমনী",
    guide: "হৃদপিণ্ডের গঠন নির্দেশিকা",
    selected: "নির্বাচিত অংশ",
    whatIs: "এটি কী?",
    whatDoes: "এটি কী কাজ করে?",
    didYouKnow: "আপনি কি জানেন?",
    exploreAnother: "অন্য অংশ নির্বাচন করুন",
    reset: "রিসেট করুন",
    disclaimer: "এই ইন্টারঅ্যাকটিভ ডায়াগ্রামটি শুধুমাত্র শিক্ষামূলক, এটি কোনো রোগ নির্ণয় করে না।",
    regions: {
      rightAtrium: {
        name: "ডান অলিন্দ (Right Atrium)",
        subtitle: "উপরের ডান প্রকোষ্ঠ",
        description: "ডান অলিন্দ শরীরের বিভিন্ন অংশ থেকে অক্সিজেন-স্বল্প রক্ত গ্রহণ করে।",
        function: "এটি ট্রাইকাসপিড ভালভের মাধ্যমে রক্ত ডান নিলয়ে পাঠায়।",
        fact: "হৃদস্পন্দনের প্রাকৃতিক পেসমেকার (SA নোড) ডান অলিন্দে থাকে।"
      },
      leftAtrium: {
        name: "বাম অলিন্দ (Left Atrium)",
        subtitle: "উপরের বাম প্রকোষ্ঠ",
        description: "বাম অলিন্দ ফুসফুস থেকে অক্সিজেন-সমৃদ্ধ রক্ত গ্রহণ করে।",
        function: "এটি মাইট্রাল ভালভের মাধ্যমে রক্ত বাম নিলয়ে পাঠায়।",
        fact: "বাম অলিন্দ ফুসফুসীয় শিরার মাধ্যমে অক্সিজেনযুক্ত রক্ত সংগ্রহ করে।"
      },
      rightVentricle: {
        name: "ডান নিলয় (Right Ventricle)",
        subtitle: "নিচের ডান প্রকোষ্ঠ",
        description: "ডান নিলয় ডান অলিন্দ থেকে রক্ত পেয়ে ফুসফুসে পাম্প করে।",
        function: "এটি পালমোনারি ভালভের মাধ্যমে রক্ত ফুসফুসে পাঠায়।",
        fact: "ফুসফুসে অক্সিজেন গ্রহণের পর রক্ত বাম দিকে ফিরে আসে।"
      },
      leftVentricle: {
        name: "বাম নিলয় (Left Ventricle)",
        subtitle: "নিচের বাম প্রকোষ্ঠ",
        description: "বাম নিলয় পুরো শরীরে অক্সিজেন-সমৃদ্ধ রক্ত পাম্প করে।",
        function: "এটি মহাধমনীর মাধ্যমে সারা শরীরে রক্ত পৌঁছানোর চাপ তৈরি করে।",
        fact: "বাম নিলয়ের পেশির প্রাচীর সবচেয়ে পুরু।"
      },
      coronary: {
        name: "করোনারি ধমনী",
        subtitle: "হৃৎপেশিতে রক্ত সরবরাহ",
        description: "করোনারি ধমনী হৃদপিণ্ডের পেশিতে অক্সিজেন-সমৃদ্ধ রক্ত পৌঁছে দেয়।",
        function: "এটি হৃদপিণ্ডকে সচল রাখতে অক্সিজেন ও পুষ্টি জোগায়।",
        fact: "করোনারি ধমনী সরু হয়ে গেলে করোনারি আর্টারি ডিজিজ হতে পারে।"
      },
      valves: {
        name: "হৃদপিণ্ডের ভালভ",
        subtitle: "রক্ত প্রবাহের দিক নিয়ন্ত্রণ করে",
        description: "হৃদপিণ্ডে চারটি ভালভ রয়েছে: ট্রাইকাসপিড, পালমোনারি, মাইট্রাল ও অ্যাওর্টিক।",
        function: "এগুলো রক্তকে একদিকে প্রবাহিত হতে সাহায্য করে এবং উল্টো প্রবাহ রোধ করে।",
        fact: "হৃদপিণ্ডের 'লাব-ডাব' শব্দ মূলত ভালভ বন্ধ হওয়ার ফলে সৃষ্টি হয়।"
      }
    },
    regionLabels: {
      rightAtrium: "ডান অলিন্দ",
      leftAtrium: "বাম অলিন্দ",
      rightVentricle: "ডান নিলয়",
      leftVentricle: "বাম নিলয়",
      coronary: "করোনারি ধমনী",
      valves: "হৃদপিণ্ডের ভালভ"
    }
  },

  Hindi: {
    eyebrow: "मानव हृदय को जानें",
    title: "इंटरैक्टिव हार्ट एक्सप्लोरर",
    intro: "हृदय के चार कक्ष, वाल्व और कोरोनरी धमनियों की कार्यप्रणाली समझने के लिए आरेख या बटन पर टैप करें।",
    anatomy: "हृदय की शारीरिक संरचना",
    educational: "इंटरैक्टिव आरेख",
    heartbeat: "किसी भी हिस्से पर टैप करें",
    oxygenPoor: "कम ऑक्सीजन वाला रक्त",
    oxygenRich: "ऑक्सीजन युक्त रक्त",
    valvesArteries: "वाल्व और कोरोनरी धमनियाँ",
    guide: "हृदय संरचना गाइड",
    selected: "चयनित हिस्सा",
    whatIs: "यह क्या है?",
    whatDoes: "यह क्या करता है?",
    didYouKnow: "क्या आप जानते हैं?",
    exploreAnother: "अन्य हिस्सा चुनें",
    reset: "रीसेट करें",
    disclaimer: "यह इंटरैक्टिव आरेख केवल स्वास्थ्य शिक्षा के लिए है, किसी बीमारी का निदान नहीं करता।",
    regions: {
      rightAtrium: {
        name: "दायाँ आलिंद (Right Atrium)",
        subtitle: "ऊपरी दायाँ कक्ष",
        description: "दायाँ आलिंद पूरे शरीर से लौटने वाला कम ऑक्सीजन वाला रक्त प्राप्त करता है।",
        function: "यह ट्राइकस्पिड वाल्व से होकर रक्त को दाएँ निलय में भेजता है।",
        fact: "हृदय का प्राकृतिक पेसमेकर (SA नोड) दाएँ आलिंद में स्थित होता है।"
      },
      leftAtrium: {
        name: "बायाँ आलिंद (Left Atrium)",
        subtitle: "ऊपरी बायाँ कक्ष",
        description: "बायाँ आलिंद फेफड़ों से आने वाला ऑक्सीजन युक्त रक्त प्राप्त करता है।",
        function: "यह माइट्रल वाल्व से होकर रक्त को बाएँ निलय में भेजता है।",
        fact: "यह पल्मोनरी शिराओं के माध्यम से शुद्ध रक्त एकत्र करता है।"
      },
      rightVentricle: {
        name: "दायाँ निलय (Right Ventricle)",
        subtitle: "निचला दायाँ कक्ष",
        description: "दायाँ निलय दाएँ आलिंद से रक्त लेकर फेफड़ों की ओर पंप करता है।",
        function: "यह पल्मोनरी वाल्व के जरिए रक्त को फेफड़ों में भेजता है।",
        fact: "फेफड़े रक्त में ऑक्सीजन मिलाकर उसे बाएँ हिस्से में लौटाते हैं।"
      },
      leftVentricle: {
        name: "बायाँ निलय (Left Ventricle)",
        subtitle: "निचला बायाँ कक्ष",
        description: "बायाँ निलय पूरे शरीर में ऑक्सीजन युक्त रक्त पंप करने वाला मुख्य कक्ष है।",
        function: "यह महाधमनी (Aorta) से पूरे शरीर में रक्त भेजने का दबाव बनाता है।",
        fact: "बाएँ निलय की मांसपेशी दीवार सबसे मोटी होती है।"
      },
      coronary: {
        name: "कोरोनरी धमनियाँ",
        subtitle: "हृदय की मांसपेशी को रक्त आपूर्ति",
        description: "कोरोनरी धमनियाँ स्वयं हृदय की मांसपेशियों तक ऑक्सीजन युक्त रक्त पहुँचाती हैं।",
        function: "ये हृदय को लगातार पंप करते रहने के लिए ऊर्जा व पोषण देती हैं।",
        fact: "कोरोनरी धमनियों में रुकावट से कोरोनरी आर्टरी डिजीज हो सकता है।"
      },
      valves: {
        name: "हृदय के वाल्व",
        subtitle: "एकतरफा रक्त प्रवाह नियंत्रण",
        description: "हृदय में चार वाल्व होते हैं: ट्राइकस्पिड, पल्मोनरी, माइट्रल और एओर्टिक।",
        function: "ये हर धड़कन पर रक्त को आगे बढ़ाते हैं और पीछे लौटने से रोकते हैं।",
        fact: "दिल की 'लब-डब' ध्वनि वाल्वों के बंद होने से उत्पन्न होती है।"
      }
    },
    regionLabels: {
      rightAtrium: "दायाँ आलिंद",
      leftAtrium: "बायाँ आलिंद",
      rightVentricle: "दायाँ निलय",
      leftVentricle: "बायाँ निलय",
      coronary: "कोरोनरी धमनियाँ",
      valves: "हृदय के वाल्व"
    }
  }
};

const regionButtons = [
  "rightAtrium",
  "leftAtrium",
  "rightVentricle",
  "leftVentricle",
  "coronary",
  "valves"
];

const regionColors = {
  rightAtrium: "#38bdf8",
  leftAtrium: "#fb7185",
  rightVentricle: "#0ea5e9",
  leftVentricle: "#e11d48",
  coronary: "#f59e0b",
  valves: "#fbbf24"
};

function HeartExplorer() {
  const { language } = useTheme();
  const t = translations[language] || translations.English;

  const [selectedRegion, setSelectedRegion] = useState("leftVentricle");
  const [hoveredRegion, setHoveredRegion] = useState(null);
  const infoBodyRef = useRef(null);

  const activeVisual = hoveredRegion || selectedRegion;
  const selected = t.regions[selectedRegion];

  useEffect(() => {
    animateRegionFeedback(infoBodyRef.current);
  }, [selectedRegion]);

  const selectRegion = (region) => {
    setSelectedRegion(region);
  };

  const regionInteractionProps = (region) => ({
    role: "button",
    tabIndex: 0,
    "aria-label": `${t.regionLabels[region]} — ${t.regions[region].subtitle}`,
    "aria-pressed": selectedRegion === region,
    onMouseEnter: () => setHoveredRegion(region),
    onMouseLeave: () => setHoveredRegion(null),
    onFocus: () => setHoveredRegion(region),
    onBlur: () => setHoveredRegion(null),
    onClick: () => selectRegion(region),
    onKeyDown: (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        selectRegion(region);
      }
    },
  });

  return (
    <section className="heart-explorer-section" aria-label={t.title}>
      <div className="heart-explorer-heading">
        <span className="heart-explorer-eyebrow">
          <HeartPulse size={16} aria-hidden="true" />
          {t.eyebrow}
        </span>

        <h2>{t.title}</h2>
        <p>{t.intro}</p>
      </div>

      <div className="heart-explorer-layout">
        <div className="heart-visual-card">
          <div className="heart-visual-top">
            <div>
              <span className="heart-live-dot" aria-hidden="true" />
              <span>{t.anatomy}</span>
            </div>

            <span className="heart-model-tag">{t.educational}</span>
          </div>

          <div className="heart-svg-stage">
            <div className="heart-glow heart-glow-one" aria-hidden="true" />
            <div className="heart-glow heart-glow-two" aria-hidden="true" />

            <svg
              viewBox="0 0 420 400"
              className="heart-anatomical-svg"
              role="group"
              aria-label="Interactive anatomical heart diagram with clickable chambers, valves, and coronary arteries"
            >
              <defs>
                <radialGradient id="hgMyocardium" cx="48%" cy="46%" r="58%">
                  <stop offset="0%" stopColor="rgba(42, 86, 98, 0.78)" />
                  <stop offset="100%" stopColor="rgba(22, 52, 62, 0.86)" />
                </radialGradient>
                <linearGradient id="hgOxygenPoor" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.82" />
                  <stop offset="100%" stopColor="#0284c7" stopOpacity="0.92" />
                </linearGradient>
                <linearGradient id="hgOxygenRich" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="#fb7185" stopOpacity="0.88" />
                  <stop offset="100%" stopColor="#e11d48" stopOpacity="0.94" />
                </linearGradient>
                <filter id="hgActiveGlow" x="-25%" y="-25%" width="150%" height="150%">
                  <feGaussianBlur stdDeviation="5" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
              </defs>

              {/* Outer pericardial / myocardial silhouette */}
              <path
                d="M196 92 C148 70, 96 105, 96 168 C96 244, 152 308, 224 352 C292 316, 330 250, 326 176 C322 114, 274 80, 226 96 Z"
                fill="url(#hgMyocardium)"
                stroke="rgba(116, 207, 198, 0.28)"
                strokeWidth="2.5"
              />

              {/* Superior & Inferior Vena Cava vessels (oxygen-poor return) */}
              <path
                d="M126 32 L126 116 C126 122, 152 122, 152 116 L152 32 Z"
                fill="#0369a1"
                stroke="#38bdf8"
                strokeOpacity="0.45"
                strokeWidth="1.5"
              />
              <path
                d="M124 274 L124 338 L150 338 L150 268 Z"
                fill="#0369a1"
                stroke="#38bdf8"
                strokeOpacity="0.45"
                strokeWidth="1.5"
              />

              {/* Pulmonary Artery Trunk branching out */}
              <path
                d="M194 180 C190 124, 196 86, 232 76 L278 72 L278 96 L236 100 C218 104, 218 130, 218 180 Z"
                fill="#0284c7"
                stroke="#38bdf8"
                strokeOpacity="0.45"
                strokeWidth="1.5"
              />

              {/* Aortic Arch */}
              <path
                d="M214 176 C214 102, 230 42, 266 36 C296 32, 314 58, 316 112 L292 114 C290 74, 280 58, 264 60 C244 64, 238 110, 238 176 Z"
                fill="#be123c"
                stroke="#fb7185"
                strokeOpacity="0.55"
                strokeWidth="1.6"
              />

              {/* Pulmonary Veins entering Left Atrium */}
              <path
                d="M306 130 L356 120 L360 138 L308 148 Z M308 158 L360 164 L358 182 L306 176 Z"
                fill="#e11d48"
                stroke="#fda4af"
                strokeOpacity="0.5"
                strokeWidth="1.4"
              />

              {/* 1. RIGHT ATRIUM (anatomical right = viewer left-upper) */}
              <g
                className={`heart-svg-region ${activeVisual === "rightAtrium" ? "is-highlighted" : ""}`}
                filter={activeVisual === "rightAtrium" ? "url(#hgActiveGlow)" : undefined}
                {...regionInteractionProps("rightAtrium")}
              >
                <path
                  d="M110 124 C106 154, 114 186, 138 198 L178 184 L176 118 C154 106, 120 108, 110 124 Z"
                  fill="url(#hgOxygenPoor)"
                  className="region-shape"
                  stroke="#7dd3fc"
                />
                <text x="142" y="158" className="region-code-label">RA</text>
              </g>

              {/* 2. RIGHT VENTRICLE (anatomical right-lower = viewer left-lower) */}
              <g
                className={`heart-svg-region ${activeVisual === "rightVentricle" ? "is-highlighted" : ""}`}
                filter={activeVisual === "rightVentricle" ? "url(#hgActiveGlow)" : undefined}
                {...regionInteractionProps("rightVentricle")}
              >
                <path
                  d="M126 208 C124 252, 158 302, 206 326 L204 202 L144 198 Z"
                  fill="url(#hgOxygenPoor)"
                  className="region-shape"
                  stroke="#38bdf8"
                />
                <text x="166" y="264" className="region-code-label">RV</text>
              </g>

              {/* 3. LEFT ATRIUM (anatomical left-upper = viewer right-upper) */}
              <g
                className={`heart-svg-region ${activeVisual === "leftAtrium" ? "is-highlighted" : ""}`}
                filter={activeVisual === "leftAtrium" ? "url(#hgActiveGlow)" : undefined}
                {...regionInteractionProps("leftAtrium")}
              >
                <path
                  d="M242 122 C268 112, 304 126, 308 158 C310 176, 294 192, 272 196 L236 184 Z"
                  fill="url(#hgOxygenRich)"
                  className="region-shape"
                  stroke="#fda4af"
                />
                <text x="274" y="160" className="region-code-label">LA</text>
              </g>

              {/* 4. LEFT VENTRICLE (thick muscular apex) */}
              <g
                className={`heart-svg-region ${activeVisual === "leftVentricle" ? "is-highlighted" : ""}`}
                filter={activeVisual === "leftVentricle" ? "url(#hgActiveGlow)" : undefined}
                {...regionInteractionProps("leftVentricle")}
              >
                <path
                  d="M220 202 L222 332 C268 308, 306 254, 302 204 L270 198 Z"
                  fill="url(#hgOxygenRich)"
                  className="region-shape"
                  stroke="#fb7185"
                />
                <text x="260" y="266" className="region-code-label">LV</text>
              </g>

              {/* 5. HEART VALVES (Tricuspid, Pulmonary, Mitral, Aortic rings) */}
              <g
                className={`heart-svg-region heart-svg-valves ${activeVisual === "valves" ? "is-highlighted" : ""}`}
                filter={activeVisual === "valves" ? "url(#hgActiveGlow)" : undefined}
                {...regionInteractionProps("valves")}
              >
                <ellipse cx="158" cy="196" rx="18" ry="8" className="valve-ring" />
                <ellipse cx="204" cy="178" rx="13" ry="7" className="valve-ring" />
                <ellipse cx="256" cy="194" rx="18" ry="8" className="valve-ring" />
                <ellipse cx="226" cy="176" rx="13" ry="7" className="valve-ring" />
              </g>

              {/* 6. CORONARY ARTERIES (LAD & Circumflex epicardial branches) */}
              <g
                className={`heart-svg-region heart-svg-coronary ${activeVisual === "coronary" ? "is-highlighted" : ""}`}
                filter={activeVisual === "coronary" ? "url(#hgActiveGlow)" : undefined}
                {...regionInteractionProps("coronary")}
              >
                <path
                  d="M214 188 C210 226, 212 268, 224 316"
                  fill="none"
                  strokeWidth="14"
                  stroke="transparent"
                />
                <path
                  d="M214 188 C210 226, 212 268, 224 316 M212 232 C192 246, 178 266, 170 284 M213 244 C236 252, 258 266, 274 282 M234 196 C264 202, 290 212, 306 230"
                  fill="none"
                  className="coronary-branch"
                />
              </g>
            </svg>

            <div className="heart-beat-caption">
              <span className="heart-beat-wave" aria-hidden="true">
                <Activity size={16} />
              </span>
              <span>
                {t.heartbeat}: <strong>{t.regionLabels[activeVisual]}</strong>
              </span>
            </div>
          </div>

          <div className="heart-visual-footer">
            <span>
              <i className="legend-blue" />
              {t.oxygenPoor}
            </span>

            <span>
              <i className="legend-red" />
              {t.oxygenRich}
            </span>

            <span>
              <i className="legend-gold" />
              {t.valvesArteries}
            </span>
          </div>
        </div>

        <div className="heart-information-card">
          <div className="heart-info-top">
            <span className="heart-info-icon" aria-hidden="true">
              <Info size={19} />
            </span>
            <span>{t.guide}</span>
          </div>

          <div ref={infoBodyRef} className="heart-info-animated-body">
            <div className="heart-selected-indicator">
              <span style={{ background: regionColors[selectedRegion] }} />
              {t.selected}
            </div>

            <h3>{selected.name}</h3>
            <p className="heart-info-subtitle">{selected.subtitle}</p>
            <div className="heart-info-divider" />

            <div className="heart-info-block">
              <h4>{t.whatIs}</h4>
              <p>{selected.description}</p>
            </div>

            <div className="heart-info-block">
              <h4>{t.whatDoes}</h4>
              <p>{selected.function}</p>
            </div>

            <div className="heart-fact-box">
              <HeartPulse size={20} aria-hidden="true" />
              <div>
                <strong>{t.didYouKnow}</strong>
                <p>{selected.fact}</p>
              </div>
            </div>
          </div>

          <div className="heart-region-picker">
            <h4>{t.exploreAnother}</h4>
            <div className="heart-region-buttons">
              {regionButtons.map((region) => (
                <button
                  type="button"
                  key={region}
                  className={selectedRegion === region ? "active" : ""}
                  onClick={() => selectRegion(region)}
                  aria-pressed={selectedRegion === region}
                  {...getRippleProps()}
                >
                  {t.regionLabels[region]}
                  <ChevronRight size={15} aria-hidden="true" />
                </button>
              ))}
            </div>
          </div>

          <button
            type="button"
            className="heart-reset-button"
            onClick={() => selectRegion("leftVentricle")}
            {...getRippleProps()}
          >
            <RotateCcw size={15} aria-hidden="true" />
            {t.reset}
          </button>
        </div>
      </div>

      <div className="heart-explorer-note">
        <Info size={17} aria-hidden="true" />
        <p>{t.disclaimer}</p>
      </div>
    </section>
  );
}

export default HeartExplorer;
