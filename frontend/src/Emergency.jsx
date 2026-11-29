import { useEffect, useState, useRef, useCallback } from "react";
import { Link } from "react-router-dom";
import { useTheme } from "./context/useTheme";
import {
  PhoneCall,
  ExternalLink,
  MapPin,
  Search,
  Maximize2,
  Minimize2,
  RefreshCw,
  AlertCircle,
  Navigation
} from "lucide-react";
import DashboardSidebar from "./DashboardSidebar";
import { ViewMoreControl } from "./components/ui";
import { useProgressiveList } from "./utils/useProgressiveList";
import { getRippleProps } from "./utils/ripple";
import { getAuthToken, getPatientProfile } from "./api/cvdClient";
import { updateStoredPatient } from "./api/authSession";

import {
  MapContainer,
  TileLayer,
  Marker,
  Popup,
  useMap
} from "react-leaflet";

import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./Emergency.css";

const DEFAULT_CENTER = [22.9734, 78.6569]; // India center

const hospitalIcon = L.divIcon({
  className: "hospital-marker",
  html: "🏥",
  iconSize: [36, 36],
  iconAnchor: [18, 18]
});

const userLocationIcon = L.divIcon({
  className: "user-marker",
  html: "📍",
  iconSize: [36, 36],
  iconAnchor: [18, 18]
});

function calculateDistance(lat1, lon1, lat2, lon2) {
  const R = 6371; // Earth radius in km
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;

  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLon / 2) ** 2;

  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return R * c;
}

function formatNominatimLabel(item) {
  if (!item) return "";
  const addr = item.address || {};
  const primary =
    item.name ||
    addr.suburb ||
    addr.neighbourhood ||
    addr.city ||
    addr.town ||
    addr.village ||
    addr.county;
  const secondary = [
    addr.city && addr.city !== primary ? addr.city : addr.town || addr.village || addr.state_district,
    addr.state,
    addr.postcode,
  ]
    .filter((v, idx, arr) => Boolean(v) && arr.indexOf(v) === idx);
  if (primary) {
    return [primary, ...secondary].slice(0, 3).join(", ");
  }
  return String(item.display_name || "")
    .split(",")
    .slice(0, 3)
    .map((s) => s.trim())
    .filter(Boolean)
    .join(", ");
}

function parseEmergencyContacts(raw) {
  if (!raw || typeof raw !== "string") return [];
  const trimmed = raw.trim();
  if (!trimmed) return [];

  const phoneRegex = /(\+?\d[\d\s\-()]{6,}\d)/;
  const rawSegments = trimmed.split(/[\n;]+/).flatMap((part) => {
    const commaParts = part.split(",");
    if (
      commaParts.length > 1 &&
      commaParts.every((cp) => phoneRegex.test(cp))
    ) {
      return commaParts;
    }
    return [part];
  });

  const relationPattern =
    /\b(mother|father|mom|dad|wife|husband|spouse|partner|brother|sister|son|daughter|friend|doctor|dr\.?|caregiver|parent|relative)\b/i;

  return rawSegments
    .map((segment, index) => {
      const cleaned = segment.trim();
      if (!cleaned) return null;

      const phoneMatch = cleaned.match(phoneRegex);
      if (!phoneMatch) return null;

      const displayPhone = phoneMatch[1].trim();
      const normalizedTel = displayPhone.replace(/[^\d+]/g, "");
      if (normalizedTel.replace(/\D/g, "").length < 7) return null;

      let remainder = cleaned
        .replace(phoneMatch[1], "")
        .replace(/^[\s\-–:|]+|[\s\-–:|]+$/g, "")
        .trim();

      let relationship = "";
      const parenRel = remainder.match(/\(([^)]+)\)/);
      if (parenRel) {
        relationship = parenRel[1].trim();
        remainder = remainder.replace(parenRel[0], "").trim();
      } else {
        const relMatch = remainder.match(relationPattern);
        if (relMatch) {
          relationship =
            relMatch[1].charAt(0).toUpperCase() + relMatch[1].slice(1).toLowerCase();
          if (remainder.toLowerCase() === relMatch[1].toLowerCase()) {
            remainder = "";
          }
        }
      }

      remainder = remainder.replace(/^[\s\-–:|]+|[\s\-–:|]+$/g, "").trim();

      return {
        id: `contact-${index}-${normalizedTel}`,
        name: remainder || "Saved Emergency Contact",
        relationship: relationship || null,
        displayPhone,
        telHref: `tel:${normalizedTel}`,
      };
    })
    .filter(Boolean);
}

function MapUpdater({ focus }) {
  const map = useMap();

  useEffect(() => {
    if (focus?.pos && Array.isArray(focus.pos) && focus.pos.length === 2) {
      map.flyTo(focus.pos, focus.zoom || 13, { duration: 0.9 });
    }
  }, [focus, map]);

  return null;
}

function MapResizeHandler({ isFullscreen, hasSearchedHospitals }) {
  const map = useMap();

  useEffect(() => {
    const syncSize = () => map.invalidateSize({ pan: false });
    const t1 = setTimeout(syncSize, 60);
    const t2 = setTimeout(syncSize, 240);
    const t3 = setTimeout(syncSize, 480);

    window.addEventListener("resize", syncSize);
    return () => {
      clearTimeout(t1);
      clearTimeout(t2);
      clearTimeout(t3);
      window.removeEventListener("resize", syncSize);
    };
  }, [isFullscreen, hasSearchedHospitals, map]);

  return null;
}

const translations = {
  English: {
    title: "Emergency Assistance",
    subtitle: "Immediate emergency dispatch services and live nearby cardiac hospital locator.",
    back: "← Back to Dashboard",
    urgentNotice: "Facing a Cardiac Emergency?",
    urgentDesc: "If someone has chest pain, shortness of breath, or fainting, dial emergency services immediately.",
    call112: "Call 112 (Emergency)",
    call102: "Call 102 / 108 (Ambulance)",
    nearby: "Nearby Hospitals",
    nearbyDescription: "Locate hospitals via OpenStreetMap using GPS or city / PIN search.",
    mapLabel: "OpenStreetMap",
    detect: "Use GPS Location",
    detecting: "Detecting...",
    manualSearchPlaceholder: "Search city, locality or PIN (e.g. Kolkata, 700091)",
    searchLocation: "Search Area",
    find: "Refresh Hospitals",
    searching: "Searching Hospitals...",
    filterPlaceholder: "Filter listed hospitals by name or street...",
    locationInitial: "Allow location access or search a city/PIN to load nearby hospitals.",
    locationLoading: "Detecting GPS coordinates...",
    locationDetected: "Location active.",
    locationErrorPermission: "Location permission denied. Search your city or PIN code manually.",
    locationErrorUnavailable: "Device location unavailable. Search your city or PIN code manually.",
    locationErrorTimeout: "Location request timed out. Retry or search manually.",
    browserError: "Geolocation is unsupported. Search your city or PIN code manually.",
    noHospitals: "No hospitals found in this search area. Try another city/PIN or open Google Maps.",
    currentLocation: "Selected Area",
    directions: "Directions",
    results: "Nearby Results",
    emptyResults: "Use GPS or enter your city / PIN above to view nearby hospitals.",
    searchingHospitals: "Searching OpenStreetMap hospital listings...",
    hospitalUnavailable: "Unnamed Medical Center",
    phone: "Phone:",
    website: "Website",
    away: "km",
    contacts: "Personal Emergency Contacts",
    contactsDescription: "Save a caregiver or primary physician contact inside your Profile for quick reference.",
    contactNote: "Verify facility hours and ambulance availability directly before travelling.",
    medicalNotice: "Important Medical Notice",
    medicalWarning: "Do not wait for an online assessment if someone has severe chest pain, radiating shoulder pain, sudden shortness of breath, fainting, or acute dizziness. Contact emergency services immediately.",
    callEmergency: "For all emergencies in India, dial 112 immediately.",
    footer: "HeartGuard AI | Emergency Assistance & Rapid Response"
  },
  Bengali: {
    title: "জরুরি সহায়তা",
    subtitle: "জরুরি পরিষেবা এবং লাইভ কাছাকাছি হাসপাতালের তাৎক্ষণিক তথ্য।",
    back: "← ড্যাশবোর্ডে ফিরে যান",
    urgentNotice: "চিকিৎসাজনিত জরুরি অবস্থা?",
    urgentDesc: "দেরি করবেন না। অবিলম্বে জরুরি নম্বরে কল করে সাহায্য নিন।",
    call112: "১১২ নম্বরে কল করুন (জাতীয় জরুরি নম্বর)",
    call102: "১০২ / ১০৮ নম্বরে কল করুন (অ্যাম্বুলেন্স)",
    nearby: "কাছাকাছি হাসপাতাল",
    nearbyDescription: "আপনার অবস্থানের আশেপাশে যাচাইকৃত হাসপাতাল এবং কার্ডিয়াক কেন্দ্র খুঁজুন।",
    mapLabel: "ওপেনস্ট্রিটম্যাপ লাইভ",
    detect: "আমার অবস্থান শনাক্ত করুন",
    detecting: "অবস্থান খোঁজা হচ্ছে...",
    manualSearchPlaceholder: "শহর, এলাকা বা পিন কোড লিখুন (যেমন: Kolkata, 700091)",
    searchLocation: "এলাকা খুঁজুন",
    find: "কাছাকাছি হাসপাতাল খুঁজুন",
    searching: "হাসপাতাল খোঁজা হচ্ছে...",
    locationInitial: "কাছাকাছি হাসপাতাল দেখতে অবস্থানের অনুমতি দিন বা এলাকা অনুসন্ধান করুন।",
    locationLoading: "ডিভাইস থেকে জিপিএস অবস্থান নেওয়া হচ্ছে...",
    locationDetected: "অবস্থান সফলভাবে শনাক্ত হয়েছে।",
    locationErrorPermission: "অবস্থানের অনুমতি মেলেনি। ব্রাউজারে অনুমতি দিন অথবা নিচের বক্সে আপনার শহর লিখুন।",
    locationErrorUnavailable: "অবস্থানের তথ্য পাওয়া যায়নি। নিচের বক্সে শহরের নাম লিখে অনুসন্ধান করুন।",
    locationErrorTimeout: "অবস্থান শনাক্ত করতে সময়সীমা শেষ হয়েছে। পুনরায় চেষ্টা করুন বা শহর অনুসন্ধান করুন।",
    browserError: "আপনার ব্রাউজার অবস্থান পরিষেবা সমর্থন করে না।",
    noHospitals: "এই ব্যাসার্ধের মধ্যে কোনো হাসপাতাল পাওয়া যায়নি। গুগল ম্যাপে অনুসন্ধান করে দেখতে পারেন।",
    currentLocation: "আপনার বর্তমান অবস্থান",
    directions: "যাওয়ার পথ দেখুন",
    results: "হাসপাতাল অনুসন্ধানের ফলাফল",
    emptyResults: "আপনার অবস্থান শনাক্ত করুন বা শহরের নাম লিখে হাসপাতাল খুঁজুন।",
    searchingHospitals: "কাছাকাছি হাসপাতাল খোঁজা হচ্ছে...",
    hospitalUnavailable: "হাসপাতালের নাম পাওয়া যায়নি",
    phone: "ফোন:",
    website: "ওয়েবসাইট",
    away: "কিমি দূরে",
    contacts: "জরুরি যোগাযোগ",
    contactsDescription: "জরুরি পরিস্থিতিতে দ্রুত যোগাযোগের জন্য নম্বর হাতের কাছে রাখুন।",
    contactNote: "জরুরি পরিস্থিতিতে পরিবারের সদস্য ও চিকিৎসকের নম্বর প্রোফাইলে যুক্ত করা যাবে।",
    medicalNotice: "জরুরি চিকিৎসা সংক্রান্ত সতর্কতা",
    medicalWarning: "তীব্র বুকে ব্যথা, শ্বাসকষ্ট বা অজ্ঞান হয়ে যাওয়ার মতো উপসর্গ দেখা দিলে অনলাইন পর্যালোচনার অপেক্ষা না করে দ্রুত ১১২ নম্বরে যোগাযোগ করুন।",
    callEmergency: "ভারতে যেকোনো জরুরি পরিস্থিতিতে অবিলম্বে ১১২ নম্বরে ফোন করুন।",
    footer: "HeartGuard AI | জরুরি সহায়তা"
  },
  Hindi: {
    title: "आपातकालीन सहायता",
    subtitle: "आपातकालीन सेवाएँ और नज़दीकी अस्पतालों का तत्काल लाइव लोकेटर।",
    back: "← डैशबोर्ड पर वापस जाएँ",
    urgentNotice: "चिकित्सा आपातकाल का सामना कर रहे हैं?",
    urgentDesc: "प्रतीक्षा न करें। तत्काल चिकित्सा सहायता के लिए तुरंत आपातकालीन नंबर पर कॉल करें।",
    call112: "112 पर कॉल करें (राष्ट्रीय आपातकाल)",
    call102: "102 / 108 पर कॉल करें (एम्बुलेंस सेवा)",
    nearby: "नज़दीकी अस्पताल एवं कार्डियक केंद्र",
    nearbyDescription: "अपने वर्तमान स्थान के आसपास सत्यापित अस्पतालों की खोज करें।",
    mapLabel: "OpenStreetMap Live",
    detect: "मेरी जीपीएस लोकेशन पता करें",
    detecting: "लोकेशन पता की जा रही है...",
    manualSearchPlaceholder: "शहर, इलाका या पिन कोड दर्ज करें (उदा. Kolkata, 700091)",
    searchLocation: "क्षेत्र खोजें",
    find: "नज़दीकी अस्पताल खोजें",
    searching: "अस्पताल खोजे जा रहे हैं...",
    locationInitial: "नज़दीकी अस्पताल देखने के लिए लोकेशन की अनुमति दें या अपना शहर खोजें।",
    locationLoading: "डिवाइस से जीपीएस लोकेशन प्राप्त की जा रही है...",
    locationDetected: "लोकेशन सफलतापूर्वक प्राप्त हो गई है।",
    locationErrorPermission: "लोकेशन अनुमति अस्वीकृत। कृपया ब्राउज़र में अनुमति दें या नीचे अपना शहर दर्ज करें।",
    locationErrorUnavailable: "डिवाइस लोकेशन अनुपलब्ध। कृपया नीचे शहर या पिन कोड खोजें।",
    locationErrorTimeout: "जीपीएस अनुरोध समय समाप्त। पुनः प्रयास करें या नीचे शहर खोजें।",
    browserError: "आपका ब्राउज़र लोकेशन सेवा का समर्थन नहीं करता।",
    noHospitals: "इस दायरे में कोई अस्पताल नहीं मिला। आप गूगल मैप्स पर भी खोज सकते हैं।",
    currentLocation: "आपकी वर्तमान लोकेशन",
    directions: "रास्ता देखें",
    results: "अस्पताल खोज परिणाम",
    emptyResults: "अपनी लोकेशन पता करें या शहर का नाम लिखकर अस्पताल खोजें।",
    searchingHospitals: "सत्यापित अस्पताल खोजे जा रहे हैं...",
    hospitalUnavailable: "अस्पताल का नाम उपलब्ध नहीं है",
    phone: "फ़ोन:",
    website: "वेबसाइट",
    away: "किमी दूर",
    contacts: "आपातकालीन संपर्क",
    contactsDescription: "संकट के समय तुरंत संपर्क के लिए महत्वपूर्ण फ़ोन नंबर तैयार रखें।",
    contactNote: "परिवार के सदस्यों और डॉक्टरों के नंबर आपकी प्रोफ़ाइल में सुरक्षित किए जा सकते हैं।",
    medicalNotice: "महत्वपूर्ण चिकित्सा सूचना",
    medicalWarning: "गंभीर सीने में दर्द, सांस लेने में तकलीफ या बेहोशी होने पर तुरंत 112 पर संपर्क करें।",
    callEmergency: "भारत में किसी भी आपातकाल के लिए 112 पर तुरंत कॉल करें।",
    footer: "HeartGuard AI | आपातकालीन सहायता"
  }
};

function Emergency() {
  const { language } = useTheme();
  const t = translations[language] || translations.English;

  const [userLocation, setUserLocation] = useState(null);
  const [mapFocus, setMapFocus] = useState({ pos: null, zoom: 13, seq: 0 });
  const [selectedHospitalId, setSelectedHospitalId] = useState(null);
  const [detectedAreaName, setDetectedAreaName] = useState("");
  const [manualQuery, setManualQuery] = useState("");
  const [hospitalFilter, setHospitalFilter] = useState("");
  const [isSearchingLocation, setIsSearchingLocation] = useState(false);

  const [suggestions, setSuggestions] = useState([]);
  const [suggestionsLoading, setSuggestionsLoading] = useState(false);
  const [suggestionsOpen, setSuggestionsOpen] = useState(false);
  const [activeSuggestionIdx, setActiveSuggestionIdx] = useState(-1);
  const [selectedSuggestion, setSelectedSuggestion] = useState(null);

  const [hasSearchedHospitals, setHasSearchedHospitals] = useState(false);
  const [hospitals, setHospitals] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [locationStatus, setLocationStatus] = useState("locationInitial");

  const [isFullscreen, setIsFullscreen] = useState(false);
  const mapContainerRef = useRef(null);
  const manualSearchRef = useRef(null);
  const autocompleteSeqRef = useRef(0);
  const skipAutocompleteQueryRef = useRef("");
  const locationSearchSeqRef = useRef(0);
  const hospitalSearchSeqRef = useRef(0);

  const [savedEmergencyRaw, setSavedEmergencyRaw] = useState(() => {
    try {
      const cached = sessionStorage.getItem("heartcarePatient");
      return cached ? JSON.parse(cached)?.emergency_contact || "" : "";
    } catch {
      return "";
    }
  });

  // Load saved profile emergency contact cleanly if authenticated
  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();
    const token = getAuthToken();
    if (!token) return undefined;

    getPatientProfile({ signal: controller.signal, clearOn401: false })
      .then((data) => {
        if (cancelled || !data) return;
        setSavedEmergencyRaw(data.emergency_contact || "");
        updateStoredPatient(data);
      })
      .catch(() => {
        // Fallback silently to cached session contact
      });

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, []);

  const emergencyContacts = parseEmergencyContacts(savedEmergencyRaw);

  // Sync browser native fullscreenexit (e.g. Esc) & lock body scroll in fullscreen overlay
  useEffect(() => {
    const onFullscreenChange = () => {
      if (!document.fullscreenElement) {
        setIsFullscreen(false);
      }
    };
    document.addEventListener("fullscreenchange", onFullscreenChange);
    return () => document.removeEventListener("fullscreenchange", onFullscreenChange);
  }, []);

  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === "Escape" && isFullscreen) {
        if (document.fullscreenElement) {
          document.exitFullscreen().catch(() => {});
        }
        setIsFullscreen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isFullscreen]);

  useEffect(() => {
    if (isFullscreen) {
      document.body.classList.add("hg-map-fullscreen-open");
    } else {
      document.body.classList.remove("hg-map-fullscreen-open");
    }
    return () => {
      document.body.classList.remove("hg-map-fullscreen-open");
    };
  }, [isFullscreen]);

  // Close autocomplete dropdown when clicking/tapping outside
  useEffect(() => {
    const handleOutside = (e) => {
      if (manualSearchRef.current && !manualSearchRef.current.contains(e.target)) {
        setSuggestionsOpen(false);
        setActiveSuggestionIdx(-1);
      }
    };
    document.addEventListener("pointerdown", handleOutside);
    return () => document.removeEventListener("pointerdown", handleOutside);
  }, []);

  // Debounced real location autocomplete via OpenStreetMap Nominatim
  useEffect(() => {
    const query = manualQuery.trim();
    if (query.length < 2) {
      return undefined;
    }

    if (skipAutocompleteQueryRef.current === query) {
      return undefined;
    }

    const seq = ++autocompleteSeqRef.current;
    const controller = new AbortController();
    const debounceId = setTimeout(async () => {
      setSuggestionsLoading(true);
      setSuggestionsOpen(true);

      try {
        const res = await fetch(
          `https://nominatim.openstreetmap.org/search?format=jsonv2&q=${encodeURIComponent(
            query
          )}&countrycodes=in&addressdetails=1&limit=6`,
          {
            signal: controller.signal,
            headers: { "Accept-Language": "en" },
          }
        );

        let data = res.ok ? await res.json() : [];
        if ((!Array.isArray(data) || data.length === 0) && seq === autocompleteSeqRef.current) {
          const globalRes = await fetch(
            `https://nominatim.openstreetmap.org/search?format=jsonv2&q=${encodeURIComponent(
              query
            )}&addressdetails=1&limit=6`,
            {
              signal: controller.signal,
              headers: { "Accept-Language": "en" },
            }
          );
          data = globalRes.ok ? await globalRes.json() : [];
        }

        if (seq !== autocompleteSeqRef.current) return;

        const mapped = (Array.isArray(data) ? data : [])
          .map((item) => {
            const lat = Number.parseFloat(item.lat);
            const lon = Number.parseFloat(item.lon);
            if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
            return {
              id: `loc-${item.place_id || item.osm_id || `${lat}-${lon}`}`,
              label: formatNominatimLabel(item),
              sublabel: String(item.display_name || ""),
              lat,
              lon,
            };
          })
          .filter(Boolean);

        setSuggestions(mapped);
        setActiveSuggestionIdx(-1);
        setSuggestionsOpen(true);
      } catch (err) {
        if (err?.name !== "AbortError" && seq === autocompleteSeqRef.current) {
          setSuggestions([]);
          setSuggestionsOpen(false);
        }
      } finally {
        if (seq === autocompleteSeqRef.current) {
          setSuggestionsLoading(false);
        }
      }
    }, 300);

    return () => {
      clearTimeout(debounceId);
      controller.abort();
    };
  }, [manualQuery]);

  // Reverse geocode lat, lon to human readable place name
  const reverseGeocode = async (lat, lon) => {
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 4000);

      const res = await fetch(
        `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}&zoom=14&addressdetails=1`,
        {
          signal: controller.signal,
          headers: {
            "Accept-Language": "en"
          }
        }
      );
      clearTimeout(timeoutId);

      if (res.ok) {
        const data = await res.json();
        const addr = data.address || {};
        const parts = [
          addr.suburb || addr.neighbourhood || addr.residential || addr.city_district,
          addr.city || addr.town || addr.village || addr.county,
          addr.state
        ].filter(Boolean);

        if (parts.length > 0) {
          setDetectedAreaName(parts.join(", "));
        } else if (data.display_name) {
          setDetectedAreaName(data.display_name.split(",").slice(0, 3).join(","));
        }
      }
    } catch {
      // Non-fatal, reverse geocode failed silently
    }
  };

  // Hospital search logic with sequence guard + Nominatim bounding box + Overpass fallback
  const fetchNearbyHospitals = useCallback(async (latitude, longitude) => {
    const requestSeq = ++hospitalSearchSeqRef.current;
    const cacheKey = `heartcare_hospitals_${latitude.toFixed(3)}_${longitude.toFixed(3)}`;

    setHasSearchedHospitals(true);

    // 1. Instant Cache Check (<1ms)
    try {
      const cached = sessionStorage.getItem(cacheKey);
      if (cached) {
        const parsed = JSON.parse(cached);
        if (Array.isArray(parsed) && parsed.length > 0) {
          if (requestSeq !== hospitalSearchSeqRef.current) return;
          setHospitals(parsed);
          setLoading(false);
          setError("");
          return;
        }
      }
    } catch {
      // ignore cache read error
    }

    setHospitals([]);
    setLoading(true);
    setError("");

    // 2. Primary Fast Search: OSM Nominatim Bounding Box (~10-12km viewbox)
    try {
      const delta = 0.09; // ~10km
      const minLon = longitude - delta;
      const maxLon = longitude + delta;
      const minLat = latitude - delta;
      const maxLat = latitude + delta;

      const nominatimUrl = `https://nominatim.openstreetmap.org/search?format=json&q=hospital&viewbox=${minLon},${maxLat},${maxLon},${minLat}&bounded=1&limit=25&addressdetails=1`;

      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 6000);

      const response = await fetch(nominatimUrl, {
        signal: controller.signal,
        headers: {
          "Accept-Language": "en"
        }
      });
      clearTimeout(timeoutId);

      if (requestSeq !== hospitalSearchSeqRef.current) return;

      if (response.ok) {
        const rawList = await response.json();
        if (requestSeq !== hospitalSearchSeqRef.current) return;

        if (Array.isArray(rawList) && rawList.length > 0) {
          const parsedList = rawList
            .map((item) => {
              const itemLat = parseFloat(item.lat);
              const itemLon = parseFloat(item.lon);
              if (isNaN(itemLat) || isNaN(itemLon)) return null;

              const dist = calculateDistance(latitude, longitude, itemLat, itemLon);
              const displayName = item.name || item.display_name.split(",")[0] || t.hospitalUnavailable;

              return {
                id: `nom-${item.place_id || item.osm_id || Math.random()}`,
                name: displayName,
                latitude: itemLat,
                longitude: itemLon,
                address: item.display_name || "",
                phone: "",
                website: "",
                distance: dist
              };
            })
            .filter(Boolean)
            .sort((a, b) => a.distance - b.distance);

          if (parsedList.length > 0) {
            if (requestSeq !== hospitalSearchSeqRef.current) return;
            setHospitals(parsedList);
            try {
              sessionStorage.setItem(cacheKey, JSON.stringify(parsedList));
            } catch {
              // ignore cache write error
            }
            setLoading(false);
            return;
          }
        }
      }
    } catch {
      // Primary Nominatim search timed out or failed, fall through to Overpass fallback
    }

    if (requestSeq !== hospitalSearchSeqRef.current) return;

    // 3. Fallback: Overpass API with node, way, relation
    try {
      const overpassQuery = `
        [out:json][timeout:10];
        (
          node["amenity"="hospital"](around:8000,${latitude},${longitude});
          way["amenity"="hospital"](around:8000,${latitude},${longitude});
          relation["amenity"="hospital"](around:8000,${latitude},${longitude});
        );
        out center 25;
      `;

      const fallbackEndpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://lz4.overpass-api.de/api/interpreter"
      ];

      let overpassData = null;
      for (const endpoint of fallbackEndpoints) {
        if (requestSeq !== hospitalSearchSeqRef.current) return;
        try {
          const ovController = new AbortController();
          const ovTimeout = setTimeout(() => ovController.abort(), 11000);
          const res = await fetch(endpoint, {
            method: "POST",
            signal: ovController.signal,
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: `data=${encodeURIComponent(overpassQuery)}`
          });
          clearTimeout(ovTimeout);
          if (res.ok) {
            overpassData = await res.json();
            break;
          }
        } catch {
          // try next endpoint
        }
      }

      if (requestSeq !== hospitalSearchSeqRef.current) return;

      if (overpassData && overpassData.elements) {
        const overpassResults = overpassData.elements
          .map((el) => {
            const elLat = el.lat ?? el.center?.lat;
            const elLon = el.lon ?? el.center?.lon;
            if (elLat == null || elLon == null) return null;

            const tags = el.tags || {};
            const name = tags.name || tags["name:en"] || t.hospitalUnavailable;

            return {
              id: `${el.type || "el"}-${el.id}`,
              name,
              latitude: elLat,
              longitude: elLon,
              address: [
                tags["addr:street"],
                tags["addr:city"],
                tags["addr:postcode"]
              ].filter(Boolean).join(", "),
              phone: tags.phone || tags["contact:phone"] || "",
              website: tags.website || tags["contact:website"] || "",
              distance: calculateDistance(latitude, longitude, elLat, elLon)
            };
          })
          .filter(Boolean)
          .sort((a, b) => a.distance - b.distance);

        if (overpassResults.length > 0) {
          setHospitals(overpassResults);
          try {
            sessionStorage.setItem(cacheKey, JSON.stringify(overpassResults));
          } catch {
            // ignore
          }
          setLoading(false);
          return;
        }
      }

      setHospitals([]);
      setError(t.noHospitals);
    } catch {
      if (requestSeq === hospitalSearchSeqRef.current) {
        setHospitals([]);
        setError(t.noHospitals);
      }
    } finally {
      if (requestSeq === hospitalSearchSeqRef.current) {
        setLoading(false);
      }
    }
  }, [t.hospitalUnavailable, t.noHospitals]);

  // GPS Location Detection with comprehensive error handling
  const getCurrentLocation = () => {
    setError("");
    setSuggestionsOpen(false);

    if (!navigator.geolocation) {
      setError(t.browserError);
      return;
    }

    setLocationStatus("locationLoading");

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const location = [
          position.coords.latitude,
          position.coords.longitude
        ];

        setUserLocation(location);
        setMapFocus((prev) => ({ pos: location, zoom: 13, seq: (prev?.seq || 0) + 1 }));
        setSelectedHospitalId(null);
        setHospitalFilter("");
        setSelectedSuggestion(null);
        setLocationStatus("locationDetected");
        reverseGeocode(location[0], location[1]);
        fetchNearbyHospitals(location[0], location[1]);
      },
      (err) => {
        if (err.code === 1) {
          setError(t.locationErrorPermission);
        } else if (err.code === 2) {
          setError(t.locationErrorUnavailable);
        } else if (err.code === 3) {
          setError(t.locationErrorTimeout);
        } else {
          setError(t.locationErrorPermission);
        }
        setLocationStatus("locationUnavailable");
      },
      {
        enableHighAccuracy: true,
        timeout: 12000,
        maximumAge: 30000
      }
    );
  };

  const applyResolvedLocation = useCallback(
    (lat, lon, displayLabel) => {
      const newCoords = [lat, lon];
      skipAutocompleteQueryRef.current = displayLabel;
      setManualQuery(displayLabel);
      setDetectedAreaName(displayLabel);
      setUserLocation(newCoords);
      setMapFocus((prev) => ({ pos: newCoords, zoom: 13, seq: (prev?.seq || 0) + 1 }));
      setSelectedHospitalId(null);
      setHospitalFilter("");
      setLocationStatus("locationDetected");
      setSuggestionsOpen(false);
      setActiveSuggestionIdx(-1);
      setError("");
      fetchNearbyHospitals(lat, lon);
    },
    [fetchNearbyHospitals]
  );

  const selectSuggestion = (item) => {
    setSelectedSuggestion(item);
    applyResolvedLocation(item.lat, item.lon, item.label);
  };

  // Manual Location Search (City, PIN, locality)
  const handleManualSearch = async (e) => {
    e?.preventDefault();

    if (activeSuggestionIdx >= 0 && suggestions[activeSuggestionIdx]) {
      selectSuggestion(suggestions[activeSuggestionIdx]);
      return;
    }

    const query = manualQuery.trim();
    if (!query) return;

    if (
      selectedSuggestion &&
      selectedSuggestion.label.toLowerCase() === query.toLowerCase()
    ) {
      applyResolvedLocation(
        selectedSuggestion.lat,
        selectedSuggestion.lon,
        selectedSuggestion.label
      );
      return;
    }

    const searchSeq = ++locationSearchSeqRef.current;
    setIsSearchingLocation(true);
    setSuggestionsOpen(false);
    setError("");

    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 7000);

      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=jsonv2&q=${encodeURIComponent(
          query
        )}&countrycodes=in&addressdetails=1&limit=3`,
        {
          signal: controller.signal,
          headers: { "Accept-Language": "en" },
        }
      );
      clearTimeout(timeoutId);

      if (searchSeq !== locationSearchSeqRef.current) return;
      if (!res.ok) {
        throw new Error("Location search failed");
      }

      let list = await res.json();
      if ((!Array.isArray(list) || list.length === 0) && searchSeq === locationSearchSeqRef.current) {
        const retryController = new AbortController();
        const retryTimeout = setTimeout(() => retryController.abort(), 7000);
        const retryRes = await fetch(
          `https://nominatim.openstreetmap.org/search?format=jsonv2&q=${encodeURIComponent(
            query
          )}&addressdetails=1&limit=3`,
          {
            signal: retryController.signal,
            headers: { "Accept-Language": "en" },
          }
        );
        clearTimeout(retryTimeout);
        if (searchSeq !== locationSearchSeqRef.current) return;
        list = retryRes.ok ? await retryRes.json() : [];
      }

      const validItem = (Array.isArray(list) ? list : []).find((candidate) => {
        const lat = Number.parseFloat(candidate?.lat);
        const lon = Number.parseFloat(candidate?.lon);
        return Number.isFinite(lat) && Number.isFinite(lon);
      });

      if (!validItem) {
        setError(
          `Could not reliably find "${query}". Select a suggested location or enter a valid city/PIN code.`
        );
        return;
      }

      const lat = Number.parseFloat(validItem.lat);
      const lon = Number.parseFloat(validItem.lon);
      const label = formatNominatimLabel(validItem) || query;
      setSelectedSuggestion({
        id: `manual-${validItem.place_id || validItem.osm_id || label}`,
        label,
        lat,
        lon,
      });
      applyResolvedLocation(lat, lon, label);
    } catch {
      if (searchSeq === locationSearchSeqRef.current) {
        setError("Unable to resolve that location right now. Check your network connection and try again.");
      }
    } finally {
      if (searchSeq === locationSearchSeqRef.current) {
        setIsSearchingLocation(false);
      }
    }
  };

  const handleManualInputKeyDown = (e) => {
    if (!suggestionsOpen || suggestions.length === 0) {
      if (e.key === "Escape") {
        setSuggestionsOpen(false);
      }
      return;
    }

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveSuggestionIdx((prev) => (prev + 1) % suggestions.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveSuggestionIdx((prev) =>
        prev <= 0 ? suggestions.length - 1 : prev - 1
      );
    } else if (e.key === "Enter" && activeSuggestionIdx >= 0) {
      e.preventDefault();
      selectSuggestion(suggestions[activeSuggestionIdx]);
    } else if (e.key === "Escape") {
      e.preventDefault();
      setSuggestionsOpen(false);
      setActiveSuggestionIdx(-1);
    }
  };

  const openGoogleMapsSearch = () => {
    if (!userLocation) {
      window.open("https://www.google.com/maps/search/hospitals+near+me", "_blank", "noopener,noreferrer");
      return;
    }
    const [lat, lon] = userLocation;
    window.open(`https://www.google.com/maps/search/hospitals/@${lat},${lon},14z`, "_blank", "noopener,noreferrer");
  };

  const getDirections = (hospital) => {
    const url = new URL("https://www.google.com/maps/dir/");
    url.searchParams.set("api", "1");

    if (userLocation) {
      url.searchParams.set(
        "origin",
        `${userLocation[0]},${userLocation[1]}`
      );
    }

    url.searchParams.set(
      "destination",
      `${hospital.latitude},${hospital.longitude}`
    );

    url.searchParams.set("travelmode", "driving");

    window.open(url.toString(), "_blank", "noopener,noreferrer");
  };

  const toggleFullscreen = async () => {
    const next = !isFullscreen;
    setIsFullscreen(next);

    const isDesktop = typeof window !== "undefined" && window.innerWidth >= 768;
    const container = mapContainerRef.current;

    if (next) {
      if (isDesktop && container?.requestFullscreen && document.fullscreenEnabled) {
        try {
          await container.requestFullscreen();
        } catch {
          // Gracefully use fixed-viewport overlay fallback
        }
      }
    } else if (document.fullscreenElement) {
      try {
        await document.exitFullscreen();
      } catch {
        // Ignore if native fullscreen already closed
      }
    }
  };

  const handleSelectHospital = (hospital) => {
    setSelectedHospitalId(hospital.id);
    setMapFocus((prev) => ({
      pos: [hospital.latitude, hospital.longitude],
      zoom: 15,
      seq: (prev?.seq || 0) + 1,
    }));
  };

  const visibleHospitals = hospitals.filter((h) => {
    const q = hospitalFilter.trim().toLowerCase();
    if (!q) return true;
    return (
      String(h.name || "").toLowerCase().includes(q) ||
      String(h.address || "").toLowerCase().includes(q)
    );
  });

  const {
    visibleItems: displayedHospitals,
    isExpanded: hospitalsExpanded,
    canToggle: canToggleHospitals,
    remainingCount: remainingHospitals,
    toggleExpanded: toggleHospitalsExpanded,
  } = useProgressiveList(visibleHospitals, {
    mobileInitial: 3,
    desktopInitial: 4,
    resetKey: `${detectedAreaName}|${hospitalFilter}|${hospitals.length}`,
  });

  return (
    <div className="emergency-page">
      <DashboardSidebar activeKey="/emergency" />

      <div className="emergency-page-main">
        <header className="emergency-header">
          <div>
            <h1>{t.title}</h1>
            <p>{t.subtitle}</p>
          </div>
        </header>

        <main className="emergency-content">
          {/* Unified High-Impact Emergency Action Section (112 & 102/108, Zero Duplicates) */}
          <section className="emergency-quick-bar" aria-label="Immediate Emergency Actions">
            <div className="quick-bar-notice">
              <span className="pulsing-red-dot" aria-hidden="true" />
              <div>
                <strong>{t.urgentNotice}</strong>
                <p>{t.urgentDesc}</p>
              </div>
            </div>

            <div className="quick-call-buttons">
              <a
                href="tel:112"
                className="quick-call-btn btn-112"
                aria-label="Call 112 National Emergency Hotline in India"
              >
                <PhoneCall size={20} aria-hidden="true" />
                <span>{t.call112}</span>
              </a>
              <a
                href="tel:102"
                className="quick-call-btn btn-102"
                aria-label="Call 102 or 108 Ambulance Dispatch in India"
              >
                <PhoneCall size={20} aria-hidden="true" />
                <span>{t.call102}</span>
              </a>
            </div>
          </section>

          {/* Hospital Locator & Map Section */}
          <section className="hospital-section">
            <div className="section-heading">
              <div>
                <h2>{t.nearby}</h2>
                <p>{t.nearbyDescription}</p>
              </div>
            </div>

            {/* Location & Search Controls Bar */}
            <div className="location-controls-bar">
              <div className="location-button-group">
                <button
                  type="button"
                  className="location-button"
                  onClick={getCurrentLocation}
                  disabled={locationStatus === "locationLoading"}
                >
                  {locationStatus === "locationLoading" ? (
                    <>
                      <RefreshCw size={16} className="spin-icon" aria-hidden="true" />
                      <span>{t.detecting}</span>
                    </>
                  ) : (
                    <>
                      <Navigation size={16} aria-hidden="true" />
                      <span>{t.detect}</span>
                    </>
                  )}
                </button>

                {userLocation && (
                  <button
                    type="button"
                    className="hospital-search-button"
                    onClick={() => fetchNearbyHospitals(userLocation[0], userLocation[1])}
                    disabled={loading}
                  >
                    {loading ? (
                      <>
                        <RefreshCw size={16} className="spin-icon" aria-hidden="true" />
                        <span>{t.searching}</span>
                      </>
                    ) : (
                      <>
                        <RefreshCw size={16} aria-hidden="true" />
                        <span>{t.find}</span>
                      </>
                    )}
                  </button>
                )}

                <button
                  type="button"
                  className="gmaps-search-button"
                  onClick={openGoogleMapsSearch}
                  title="Search directly on Google Maps"
                >
                  <ExternalLink size={16} aria-hidden="true" />
                  <span>Google Maps</span>
                </button>
              </div>

              {/* Manual Location Search with Live Autocomplete */}
              <form
                ref={manualSearchRef}
                className="manual-location-form"
                onSubmit={handleManualSearch}
                role="search"
              >
                <div className="manual-input-wrapper">
                  <MapPin size={16} className="input-pin-icon" aria-hidden="true" />
                  <input
                    type="text"
                    value={manualQuery}
                    onChange={(e) => {
                      const nextVal = e.target.value;
                      skipAutocompleteQueryRef.current = "";
                      setSelectedSuggestion(null);
                      setManualQuery(nextVal);
                      if (nextVal.trim().length < 2) {
                        autocompleteSeqRef.current += 1;
                        setSuggestions([]);
                        setSuggestionsLoading(false);
                        setSuggestionsOpen(false);
                        setActiveSuggestionIdx(-1);
                      }
                    }}
                    onFocus={() => {
                      if (suggestions.length > 0 && manualQuery.trim().length >= 2) {
                        setSuggestionsOpen(true);
                      }
                    }}
                    onKeyDown={handleManualInputKeyDown}
                    placeholder={t.manualSearchPlaceholder}
                    aria-label="Enter city, locality or PIN code"
                    aria-autocomplete="list"
                    aria-expanded={suggestionsOpen}
                    aria-controls="emergency-location-suggestions"
                    autoComplete="off"
                    className="manual-location-input"
                  />

                  {suggestionsOpen && (
                    <div
                      id="emergency-location-suggestions"
                      className="location-suggestions-dropdown"
                      role="listbox"
                      aria-label="Location suggestions"
                    >
                      {suggestionsLoading && (
                        <div className="location-suggestion-status">
                          <RefreshCw size={14} className="spin-icon" aria-hidden="true" />
                          <span>Searching locations...</span>
                        </div>
                      )}

                      {!suggestionsLoading && suggestions.length === 0 && (
                        <div className="location-suggestion-status">
                          No matching places found. Try a city or 6-digit PIN.
                        </div>
                      )}

                      {!suggestionsLoading &&
                        suggestions.map((item, idx) => (
                          <button
                            key={item.id}
                            type="button"
                            role="option"
                            aria-selected={activeSuggestionIdx === idx}
                            className={`location-suggestion-item ${
                              activeSuggestionIdx === idx ? "is-active" : ""
                            }`}
                            onClick={() => selectSuggestion(item)}
                          >
                            <MapPin size={14} aria-hidden="true" />
                            <div className="location-suggestion-text">
                              <strong>{item.label}</strong>
                              {item.sublabel && <span>{item.sublabel}</span>}
                            </div>
                          </button>
                        ))}
                    </div>
                  )}
                </div>
                <button
                  type="submit"
                  className="manual-search-btn"
                  disabled={isSearchingLocation || !manualQuery.trim()}
                >
                  {isSearchingLocation ? (
                    <RefreshCw size={15} className="spin-icon" aria-hidden="true" />
                  ) : (
                    <Search size={15} aria-hidden="true" />
                  )}
                  <span>{t.searchLocation}</span>
                </button>
              </form>
            </div>

            {/* Active Location Info Pill */}
            {detectedAreaName && (
              <div className="detected-area-pill">
                <MapPin size={15} aria-hidden="true" />
                <span>Detected Area: <strong>{detectedAreaName}</strong></span>
              </div>
            )}

            <p className="location-message">
              {t[locationStatus] || t.locationInitial}
            </p>

            {error && (
              <div className="emergency-error" role="alert">
                <AlertCircle size={18} className="error-icon" aria-hidden="true" />
                <span>{error}</span>
              </div>
            )}

            {/* Interactive Map + Conditional Results Grid */}
            <div
              className={`emergency-locator-grid ${
                hasSearchedHospitals
                  ? "emergency-locator-grid--split"
                  : "emergency-locator-grid--map-only"
              }`}
            >
              <div
                ref={mapContainerRef}
                className={`emergency-map ${isFullscreen ? "map-fullscreen" : ""}`}
              >
                <div className="map-action-overlay">
                  <button
                    type="button"
                    className="map-fullscreen-btn"
                    onClick={toggleFullscreen}
                    title={isFullscreen ? "Exit Fullscreen (Esc)" : "Expand Map Fullscreen"}
                    aria-label={isFullscreen ? "Exit Fullscreen" : "Expand Map Fullscreen"}
                  >
                    {isFullscreen ? (
                      <>
                        <Minimize2 size={16} aria-hidden="true" />
                        <span>Exit Fullscreen</span>
                      </>
                    ) : (
                      <>
                        <Maximize2 size={16} aria-hidden="true" />
                        <span>Fullscreen Map</span>
                      </>
                    )}
                  </button>
                </div>

                <MapContainer
                  center={DEFAULT_CENTER}
                  zoom={5}
                  scrollWheelZoom={true}
                  className="leaflet-map"
                >
                  <TileLayer
                    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                    url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  />

                  <MapUpdater focus={mapFocus} />
                  <MapResizeHandler
                    isFullscreen={isFullscreen}
                    hasSearchedHospitals={hasSearchedHospitals}
                  />

                  {userLocation && (
                    <Marker position={userLocation} icon={userLocationIcon}>
                      <Popup>
                        <strong>{t.currentLocation}</strong>
                        {detectedAreaName && <div>{detectedAreaName}</div>}
                      </Popup>
                    </Marker>
                  )}

                  {visibleHospitals.map((hospital) => (
                    <Marker
                      key={hospital.id}
                      position={[hospital.latitude, hospital.longitude]}
                      icon={hospitalIcon}
                    >
                      <Popup>
                        <div className="popup-hospital-card">
                          <strong>{hospital.name}</strong>
                          <div className="popup-dist">{hospital.distance.toFixed(2)} {t.away}</div>
                          {hospital.address && <div className="popup-addr">{hospital.address}</div>}
                          <button
                            type="button"
                            className="popup-dir-btn"
                            onClick={() => getDirections(hospital)}
                          >
                            {t.directions}
                          </button>
                        </div>
                      </Popup>
                    </Marker>
                  ))}
                </MapContainer>
              </div>

              {/* Hospital Search Results List — shown only after GPS or manual search */}
              {hasSearchedHospitals && (
                <div className="hospital-results">
                  <div className="results-header">
                    <h3>{t.results || "Nearby Results"}</h3>
                    {hospitals.length > 0 && (
                      <span className="results-count-badge">
                        {visibleHospitals.length} listed
                      </span>
                    )}
                  </div>

                  {hospitals.length > 0 && (
                    <div className="hospital-filter-row">
                      <Search size={14} aria-hidden="true" />
                      <input
                        type="text"
                        value={hospitalFilter}
                        onChange={(e) => setHospitalFilter(e.target.value)}
                        placeholder={t.filterPlaceholder || "Filter listed hospitals..."}
                        aria-label="Filter listed hospitals"
                      />
                    </div>
                  )}

                  {!loading && hospitals.length === 0 && (
                    <div className="empty-hospitals">
                      <p>{error || t.noHospitals}</p>
                      <button
                        type="button"
                        className="gmaps-search-button empty-gmaps-btn"
                        onClick={openGoogleMapsSearch}
                      >
                        <ExternalLink size={16} aria-hidden="true" />
                        <span>Search on Google Maps</span>
                      </button>
                    </div>
                  )}

                  {!loading && hospitals.length > 0 && visibleHospitals.length === 0 && (
                    <div className="empty-hospitals">
                      <p>No hospitals match &ldquo;{hospitalFilter}&rdquo;.</p>
                      <button
                        type="button"
                        className="gmaps-search-button empty-gmaps-btn"
                        onClick={() => setHospitalFilter("")}
                      >
                        Reset Filter
                      </button>
                    </div>
                  )}

                  {loading && (
                    <div className="loading-hospitals-state">
                      <RefreshCw size={22} className="spin-icon" aria-hidden="true" />
                      <p>{t.searchingHospitals}</p>
                    </div>
                  )}

                  <div className="hospital-cards-grid">
                    {displayedHospitals.map((hospital) => (
                      <div
                        className={`hospital-result-card ${
                          selectedHospitalId === hospital.id ? "is-selected" : ""
                        }`}
                        key={hospital.id}
                        onClick={() => handleSelectHospital(hospital)}
                        {...getRippleProps()}
                      >
                        <div className="hospital-card-content">
                          <div className="hospital-card-header">
                            <h4>{hospital.name}</h4>
                            <span className="distance-badge">
                              <MapPin size={12} aria-hidden="true" />
                              <span>{hospital.distance.toFixed(2)} {t.away}</span>
                            </span>
                          </div>

                          {hospital.address && (
                            <p className="hospital-card-addr">{hospital.address}</p>
                          )}

                          {hospital.phone && (
                            <p className="hospital-card-phone">
                              {t.phone}{" "}
                              <a href={`tel:${hospital.phone}`} onClick={(e) => e.stopPropagation()}>
                                {hospital.phone}
                              </a>
                            </p>
                          )}
                        </div>

                        <button
                          type="button"
                          className="directions-button"
                          onClick={(e) => {
                            e.stopPropagation();
                            getDirections(hospital);
                          }}
                          aria-label={`Get directions to ${hospital.name}`}
                        >
                          <Navigation size={14} aria-hidden="true" />
                          <span>{t.directions}</span>
                        </button>
                      </div>
                    ))}
                  </div>

                  <ViewMoreControl
                    canToggle={canToggleHospitals}
                    isExpanded={hospitalsExpanded}
                    remainingCount={remainingHospitals}
                    onToggle={toggleHospitalsExpanded}
                    itemLabel="hospitals"
                  />
                </div>
              )}
            </div>
          </section>

          {/* Personal Emergency Contacts with Direct Tel Calling */}
          <section className="contacts-section" aria-label="Personal Emergency Contacts">
            <div className="contacts-section-inner">
              <div className="contacts-section-copy">
                <h2>{t.contacts}</h2>
                <p>{t.contactsDescription}</p>
              </div>
              <Link to="/profile#emergency-contact" className="contacts-profile-btn">
                {emergencyContacts.length > 0 ? "Edit Contacts" : "Add Emergency Contact"}
              </Link>
            </div>

            {emergencyContacts.length > 0 ? (
              <div className="emergency-contacts-list">
                {emergencyContacts.map((contact) => (
                  <div key={contact.id} className="emergency-contact-card">
                    <div className="emergency-contact-meta">
                      <div className="emergency-contact-title-row">
                        <strong>{contact.name}</strong>
                        {contact.relationship && (
                          <span className="emergency-contact-rel">{contact.relationship}</span>
                        )}
                      </div>
                      <span className="emergency-contact-phone hg-tabular">
                        {contact.displayPhone}
                      </span>
                    </div>
                    <a
                      href={contact.telHref}
                      className="emergency-contact-call-btn"
                      aria-label={`Call ${contact.name} at ${contact.displayPhone}`}
                    >
                      <PhoneCall size={16} aria-hidden="true" />
                      <span>Call</span>
                    </a>
                  </div>
                ))}
              </div>
            ) : savedEmergencyRaw.trim() ? (
              <div className="emergency-contacts-empty">
                <span>
                  Saved note: <strong>{savedEmergencyRaw}</strong> — add a phone number in Profile to enable direct calling.
                </span>
              </div>
            ) : (
              <div className="emergency-contacts-empty">
                <span>No emergency contact saved.</span>
              </div>
            )}
          </section>
        </main>

        <footer className="emergency-footer">
          <p>{t.footer}</p>
        </footer>
      </div>
    </div>
  );
}

export default Emergency;
