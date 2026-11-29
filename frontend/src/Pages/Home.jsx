
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useTheme } from "../context/useTheme";
import BrandMark from "../components/BrandMark";
import { getRippleProps } from "../utils/ripple";
import { animateHeroExperience } from "../utils/gsapAnimations";

import {
  HeartPulse, Activity, ShieldCheck, BrainCircuit,
  Stethoscope, Droplets, Wind, Pill,
  Syringe, Hospital, ClipboardList, PhoneCall, Users,
  HeartHandshake, CheckCircle2, Bot, Home as HomeIcon,
  Info, LayoutGrid, LifeBuoy, LayoutDashboard, UserRound,
  LogOut, LogIn
} from "lucide-react";

import "./Home.css";

const translations = {
  English: {
    nav: ["Home", "About", "Features", "Lifeline", "Login", "Get Started"],
    dashboard: "Dashboard",
    profile: "Profile",
    logout: "Logout",
    heroTitle: "Take Care of Your Heart.",
    heroTitle2: "Live a Healthier Life.",
    heroDescription: "HeartGuard AI brings together heart-health awareness, intelligent assessment tools, healthcare resources and emergency support to help you make informed decisions about your health.",
    startAssessment: "Start Assessment",
    liveMonitoring: "Live Health Monitoring (Simulated)",
    explorePlatform: "Explore Platform",
    highlights: ["Health Awareness", "AI Assistance", "Emergency Support"],
    heartHealth: "Heart Health",
    understandHealth: "Understand your heart",
    stayInformed: "Stay Informed",
    informedDecisions: "Make informed decisions",
    trust: ["Health Awareness", "AI Assistance", "Heart Monitoring", "Stay Informed"],
    aboutLabel: "ABOUT HEARTGUARD AI",
    aboutTitle: "Bringing Heart Health",
    aboutTitle2: "Closer to Everyone",
    aboutP1: "HeartGuard AI is a healthcare-focused platform designed to make heart-health information, assessment tools and essential healthcare resources easier to access.",
    aboutP2: "Our goal is to combine technology and healthcare awareness to help people understand potential risks, learn preventive practices and find relevant support.",
    aboutPoints: ["Accessible heart-health information", "Technology-assisted assessment", "Healthcare resource information"],
    exploreHeartGuardAI: "Explore HeartGuard AI",
    aiLabel: "HEARTWISE AI",
    aiTitle: "Your Intelligent Heart Health Companion",
    aiDescription: "HeartWise AI provides interactive cardiovascular health education powered by Gemini, helping you understand risk metrics, preventive habits, and warning signs.",
    exploreAI: "Open HeartWise AI",
    aiDisclaimer: "AI guidance is informational and does not replace professional medical diagnosis or emergency care.",
    lifelineLabel: "HEARTGUARD AI LIFELINE",
    lifelineTitle: "Essential Healthcare",
    lifelineTitle2: "Resources in One Place",
    lifelineDescription: "Find information about important heart-related medicines, emergency injections, medical equipment, blood resources and oxygen support across India.",
    lifelineCategories: ["Heart Medicines", "Emergency Injections", "Medical Equipment", "Blood Resources", "Oxygen Supply", "Healthcare Support"],
    lifelineButton: "Explore HeartGuard AI Lifeline",
    lifelineNote: "Resource information is for reference. Verify availability directly with providers before travelling or purchasing.",
    lifelineCaption: "Care when it matters.",
    lifelineSubcaption: "Healthcare resource information in one place",
    services: "OUR SERVICES",
    featuresTitle: "Everything You Need for",
    featuresTitle2: "Better Heart Health",
    featuresDescription: "Explore the tools and services available through the HeartGuard AI platform.",
    featureTitles: [
      "Heart Risk Assessment", "HeartWise AI", "Health Awareness",
      "HeartGuard AI Lifeline", "Find Doctors (Demo)", "Emergency Support",
      "Patient Dashboard", "Doctor Portal (Demo)"
    ],
    featureDescriptions: [
      "Evaluate 11 clinical and lifestyle parameters to understand potential cardiovascular risk patterns.",
      "Ask cardiovascular wellness and prevention questions using the integrated HeartWise AI assistant.",
      "Learn about cardiovascular health, preventive habits, circulatory conditions, and important warning signs.",
      "Explore sample listings for heart-related medicines, emergency equipment, blood and oxygen resource directories.",
      "Discover sample doctor profiles and experience a local demonstration booking workflow.",
      "Access emergency assistance information and nearby hospital directions via interactive map.",
      "Access your personal health dashboard and manage your assessment records.",
      "A simulated appointment management dashboard preview for doctors and healthcare staff."
    ],
    featureLabels: [
      "Start Assessment", "Explore AI", "Learn More", "Explore Resources",
      "Find Doctors", "Get Assistance", "Open Dashboard", "Doctor Portal"
    ],
    emergencyLabel: "EMERGENCY SUPPORT",
    emergencyTitle: "Every Second Matters.",
    emergencyTitle2: "Know Where to Get Help.",
    emergencyDescription: "Access emergency assistance information and healthcare support when you need it. If someone has symptoms of a heart attack, contact local emergency services immediately.",
    emergencyButton: "Access Emergency Support",
    bottomLabel: "YOUR HEALTH MATTERS",
    bottomTitle: "Start Your Heart Health Journey Today",
    bottomDescription: "Explore HeartGuard AI and take a more informed approach to understanding and caring for your heart.",
    footerDescription: "Technology-assisted heart-health awareness, assessment and healthcare resource information.",
    quickLinks: "Quick Links",
    aboutUs: "About Us",
    ourServices: "Our Services",
    riskAssessment: "Risk Assessment",
    account: "Account",
    register: "Register",
    patientDashboard: "Patient Dashboard",
    footerDisclaimer: "HeartGuard AI provides informational support and is not a substitute for professional medical advice.",
    rights: "All Rights Reserved."
  },

  Bengali: {
    nav: ["হোম", "আমাদের সম্পর্কে", "বৈশিষ্ট্য", "লাইফলাইন", "লগইন", "শুরু করুন"],
    dashboard: "ড্যাশবোর্ড",
    profile: "প্রোফাইল",
    logout: "লগআউট",
    heroBadge: "আপনার হৃদ্‌স্বাস্থ্যের সঙ্গী",
    heroTitle: "আপনার হৃদয়ের যত্ন নিন।",
    heroTitle2: "সুস্থ জীবনযাপন করুন।",
    heroDescription: "HeartGuard AI হৃদ্‌স্বাস্থ্য সচেতনতা, স্বাস্থ্য মূল্যায়ন, চিকিৎসা সংক্রান্ত তথ্য এবং জরুরি সহায়তা একসঙ্গে প্রদান করে, যাতে আপনি নিজের স্বাস্থ্য সম্পর্কে সচেতন সিদ্ধান্ত নিতে পারেন।",
    startAssessment: "মূল্যায়ন শুরু করুন",
    liveMonitoring: "লাইভ স্বাস্থ্য পর্যবেক্ষণ (সিমুলেটেড)",
    explorePlatform: "প্ল্যাটফর্ম দেখুন",
    highlights: ["স্বাস্থ্য সচেতনতা", "AI সহায়তা", "জরুরি সহায়তা"],
    heartHealth: "হৃদ্‌স্বাস্থ্য",
    understandHealth: "নিজের স্বাস্থ্য বুঝুন",
    stayInformed: "সচেতন থাকুন",
    informedDecisions: "সঠিক সিদ্ধান্ত নিন",
    trust: ["স্বাস্থ্য সচেতনতা", "AI সহায়তা", "হৃদ্‌স্বাস্থ্য পর্যবেক্ষণ", "সচেতন থাকুন"],
    aboutLabel: "HEARTGUARD AI সম্পর্কে",
    aboutTitle: "হৃদ্‌স্বাস্থ্যকে",
    aboutTitle2: "সবার আরও কাছে নিয়ে আসা",
    aboutP1: "HeartGuard AI একটি স্বাস্থ্যভিত্তিক প্ল্যাটফর্ম, যা হৃদ্‌স্বাস্থ্য সম্পর্কিত তথ্য, স্বাস্থ্য মূল্যায়ন এবং প্রয়োজনীয় চিকিৎসা সংক্রান্ত তথ্য সহজে পেতে সাহায্য করে।",
    aboutP2: "প্রযুক্তি ও স্বাস্থ্য সচেতনতার সমন্বয়ে সম্ভাব্য ঝুঁকি বোঝা, প্রতিরোধমূলক অভ্যাস শেখা এবং প্রয়োজনীয় সহায়তা খুঁজে পেতে সাহায্য করাই আমাদের লক্ষ্য।",
    aboutPoints: ["সহজে হৃদ্‌স্বাস্থ্য সংক্রান্ত তথ্য", "প্রযুক্তিনির্ভর স্বাস্থ্য মূল্যায়ন", "চিকিৎসা সংক্রান্ত তথ্য"],
    exploreHeartGuardAI: "HeartGuard AI দেখুন",
    aiLabel: "HEARTWISE AI",
    aiTitle: "আপনার বুদ্ধিমান হৃদ্‌স্বাস্থ্য সহায়ক",
    aiDescription: "HeartWise AI-এর মাধ্যমে হৃদ্‌স্বাস্থ্য, প্রতিরোধমূলক অভ্যাস এবং ঝুঁকির কারণ সম্পর্কে শিক্ষামূলক তথ্য জানুন।",
    exploreAI: "HeartWise AI খুলুন",
    aiDisclaimer: "AI-এর তথ্য শুধুমাত্র শিক্ষামূলক। এটি চিকিৎসকের রোগ নির্ণয় বা জরুরি চিকিৎসার বিকল্প নয়।",
    lifelineLabel: "HEARTGUARD AI লাইফলাইন",
    lifelineTitle: "প্রয়োজনীয় চিকিৎসা",
    lifelineTitle2: "সংক্রান্ত তথ্য এক জায়গায়",
    lifelineDescription: "ভারতজুড়ে হৃদ্‌রোগের ওষুধ, জরুরি ইনজেকশন, চিকিৎসা সরঞ্জাম, রক্ত এবং অক্সিজেন সহায়তা সম্পর্কে তথ্য খুঁজুন।",
    lifelineCategories: ["হৃদ্‌রোগের ওষুধ", "জরুরি ইনজেকশন", "চিকিৎসা সরঞ্জাম", "রক্তের তথ্য", "অক্সিজেন সরবরাহ", "চিকিৎসা সহায়তা"],
    lifelineButton: "HeartGuard AI লাইফলাইন দেখুন",
    lifelineNote: "এই তথ্য শুধুমাত্র রেফারেন্সের জন্য। যাওয়ার আগে বা কেনার আগে সরবরাহকারীর সঙ্গে যোগাযোগ করে প্রাপ্যতা যাচাই করুন।",
    lifelineCaption: "প্রয়োজনের সময় সহায়তা।",
    lifelineSubcaption: "চিকিৎসা সংক্রান্ত তথ্য এক জায়গায়",
    services: "আমাদের পরিষেবা",
    featuresTitle: "হৃদ্‌স্বাস্থ্যের জন্য",
    featuresTitle2: "আপনার প্রয়োজনীয় সবকিছু",
    featuresDescription: "HeartGuard AI প্ল্যাটফর্মে উপলব্ধ পরিষেবা ও সরঞ্জামগুলি দেখুন।",
    featureTitles: ["হৃদ্‌রোগের ঝুঁকি মূল্যায়ন", "HeartWise AI", "স্বাস্থ্য সচেতনতা", "HeartGuard AI লাইফলাইন (ডেমো)", "চিকিৎসক খুঁজুন (ডেমো)", "জরুরি সহায়তা", "রোগীর ড্যাশবোর্ড", "চিকিৎসক পোর্টাল (ডেমো)"],
    featureDescriptions: [
      "৭০,০০০+ রেকর্ডে প্রশিক্ষিত পরীক্ষামূলক মডেলের মাধ্যমে ১১টি গুরুত্বপূর্ণ স্বাস্থ্য সূচক মূল্যায়ন করুন।",
      "সমন্বিত HeartWise AI সহায়কের সঙ্গে হৃদ্‌স্বাস্থ্য বিষয়ক শিক্ষামূলক প্রশ্নোত্তর দেখুন।",
      "হৃদ্‌স্বাস্থ্য, প্রতিরোধমূলক অভ্যাস, সংবহনতন্ত্রের রোগ এবং সতর্কতামূলক লক্ষণ সম্পর্কে জানুন।",
      "হৃদ্‌রোগের ওষুধ, জরুরি সরঞ্জাম, রক্ত এবং অক্সিজেন সংক্রান্ত ডিরেক্টরির নমুনা তালিকা দেখুন।",
      "নমুনা বিশেষজ্ঞ চিকিৎসকের প্রোফাইল ব্রাউজ করুন এবং স্থানীয় ডেমো বুকিং পদ্ধতি পরীক্ষা করুন।",
      "জরুরি সহায়তা এবং মানচিত্রের মাধ্যমে কাছাকাছি হাসপাতালের দিকনির্দেশ পান।",
      "নিজের স্বাস্থ্য ড্যাশবোর্ড এবং মূল্যায়নের রেকর্ড পরিচালনা করুন।",
      "স্বাস্থ্যসেবা পেশাদারদের জন্য অ্যাপয়েন্টমেন্ট পরিচালনার একটি সিমুলেটেড ওয়ার্কস্পেস ডেমো।"
    ],
    featureLabels: ["মূল্যায়ন শুরু করুন", "AI প্রিভিউ", "আরও জানুন", "তথ্য দেখুন", "চিকিৎসক খুঁজুন", "সহায়তা নিন", "ড্যাশবোর্ড খুলুন", "চিকিৎসক পোর্টাল"],
    emergencyLabel: "জরুরি সহায়তা",
    emergencyTitle: "প্রতিটি সেকেন্ড গুরুত্বপূর্ণ।",
    emergencyTitle2: "কোথায় সাহায্য পাবেন জানুন।",
    emergencyDescription: "প্রয়োজনের সময় জরুরি সহায়তা এবং স্বাস্থ্যসেবার তথ্য পান। কারও হার্ট অ্যাটাকের লক্ষণ দেখা দিলে অবিলম্বে স্থানীয় জরুরি পরিষেবায় যোগাযোগ করুন।",
    emergencyButton: "জরুরি সহায়তা নিন",
    bottomLabel: "আপনার স্বাস্থ্য গুরুত্বপূর্ণ",
    bottomTitle: "আজই হৃদ্‌স্বাস্থ্যের যত্ন শুরু করুন",
    bottomDescription: "HeartGuard AI ব্যবহার করে নিজের হৃদ্‌স্বাস্থ্য সম্পর্কে আরও সচেতন হোন।",
    footerDescription: "প্রযুক্তিনির্ভর হৃদ্‌স্বাস্থ্য সচেতনতা, মূল্যায়ন এবং চিকিৎসা সংক্রান্ত তথ্য।",
    quickLinks: "দ্রুত লিঙ্ক",
    aboutUs: "আমাদের সম্পর্কে",
    ourServices: "আমাদের পরিষেবা",
    riskAssessment: "ঝুঁকি মূল্যায়ন",
    account: "অ্যাকাউন্ট",
    register: "নিবন্ধন",
    patientDashboard: "রোগীর ড্যাশবোর্ড",
    footerDisclaimer: "HeartGuard AI তথ্যভিত্তিক সহায়তা প্রদান করে। এটি পেশাদার চিকিৎসকের পরামর্শের বিকল্প নয়।",
    rights: "সর্বস্বত্ব সংরক্ষিত।"
  },

  Hindi: {
    nav: ["होम", "हमारे बारे में", "विशेषताएँ", "लाइफलाइन", "लॉगिन", "शुरू करें"],
    dashboard: "डैशबोर्ड",
    profile: "प्रोफ़ाइल",
    logout: "लॉगआउट",
    heroBadge: "आपके हृदय स्वास्थ्य का साथी",
    heroTitle: "अपने दिल का ख्याल रखें।",
    heroTitle2: "स्वस्थ जीवन जिएँ।",
    heroDescription: "HeartGuard AI हृदय स्वास्थ्य जागरूकता, मूल्यांकन उपकरण, स्वास्थ्य सेवाओं की जानकारी और आपातकालीन सहायता को एक साथ लाता है, ताकि आप अपने स्वास्थ्य के बारे में सही निर्णय ले सकें।",
    startAssessment: "मूल्यांकन शुरू करें",
    liveMonitoring: "लाइव स्वास्थ्य निगरानी (सिम्युलेटेड)",
    explorePlatform: "प्लेटफ़ॉर्म देखें",
    highlights: ["स्वास्थ्य जागरूकता", "AI सहायता", "आपातकालीन सहायता"],
    heartHealth: "हृदय स्वास्थ्य",
    understandHealth: "अपने स्वास्थ्य को समझें",
    stayInformed: "जानकारी रखें",
    informedDecisions: "सोच-समझकर निर्णय लें",
    trust: ["स्वास्थ्य जागरूकता", "AI सहायता", "हृदय निगरानी", "जानकारी रखें"],
    aboutLabel: "HEARTGUARD AI के बारे में",
    aboutTitle: "हृदय स्वास्थ्य को",
    aboutTitle2: "हर किसी के करीब लाना",
    aboutP1: "HeartGuard AI एक स्वास्थ्य-केंद्रित प्लेटफ़ॉर्म है, जो हृदय स्वास्थ्य की जानकारी, मूल्यांकन उपकरण और आवश्यक स्वास्थ्य सेवाओं की जानकारी को आसानी से उपलब्ध कराने के लिए बनाया गया है।",
    aboutP2: "हमारा उद्देश्य तकनीक और स्वास्थ्य जागरूकता को जोड़कर लोगों को संभावित जोखिम समझने, बचाव के तरीके सीखने और सही सहायता खोजने में मदद करना है।",
    aboutPoints: ["आसानी से उपलब्ध हृदय स्वास्थ्य जानकारी", "तकनीक-सहायता प्राप्त मूल्यांकन", "स्वास्थ्य सेवाओं की जानकारी"],
    exploreHeartGuardAI: "HeartGuard AI देखें",
    aiLabel: "HEARTWISE AI",
    aiTitle: "आपका बुद्धिमान हृदय स्वास्थ्य साथी",
    aiDescription: "HeartWise AI हृदय स्वास्थ्य मार्गदर्शन, रोकथाम की आदतें और जोखिम से जुड़े संकेत समझने में मदद करने वाला इंटरैक्टिव शैक्षिक सहायक है।",
    exploreAI: "HeartWise AI खोलें",
    aiDisclaimer: "AI की जानकारी केवल शैक्षिक उद्देश्य के लिए है। यह डॉक्टर की जाँच या आपातकालीन चिकित्सा का विकल्प नहीं है।",
    lifelineLabel: "HEARTGUARD AI लाइफलाइन",
    lifelineTitle: "आवश्यक स्वास्थ्य सेवाओं की",
    lifelineTitle2: "जानकारी एक ही जगह",
    lifelineDescription: "भारत में हृदय संबंधी दवाओं, आपातकालीन इंजेक्शन, चिकित्सा उपकरण, रक्त और ऑक्सीजन सहायता की जानकारी प्राप्त करें।",
    lifelineCategories: ["हृदय की दवाएँ", "आपातकालीन इंजेक्शन", "चिकित्सा उपकरण", "रक्त संसाधन", "ऑक्सीजन आपूर्ति", "स्वास्थ्य सहायता"],
    lifelineButton: "HeartGuard AI लाइफलाइन देखें",
    lifelineNote: "यह जानकारी केवल संदर्भ के लिए है। यात्रा करने या खरीदने से पहले प्रदाता से उपलब्धता की पुष्टि करें।",
    lifelineCaption: "ज़रूरत के समय सहायता।",
    lifelineSubcaption: "स्वास्थ्य सेवाओं की जानकारी एक ही जगह",
    services: "हमारी सेवाएँ",
    featuresTitle: "बेहतर हृदय स्वास्थ्य के लिए",
    featuresTitle2: "आपकी ज़रूरत की हर सुविधा",
    featuresDescription: "HeartGuard AI प्लेटफ़ॉर्म पर उपलब्ध सुविधाओं और सेवाओं को देखें।",
    featureTitles: ["हृदय जोखिम मूल्यांकन", "HeartWise AI", "स्वास्थ्य जागरूकता", "HeartGuard AI लाइफलाइन (डेमो)", "डॉक्टर खोजें (डेमो)", "आपातकालीन सहायता", "रोगी डैशबोर्ड", "डॉक्टर पोर्टल (डेमो)"],
    featureDescriptions: [
      "11 प्रमुख स्वास्थ्य और जीवनशैली मापदंडों का मूल्यांकन करके संभावित हृदय जोखिम संकेत समझें।",
      "एकीकृत HeartWise AI सहायक के साथ हृदय स्वास्थ्य मार्गदर्शन और रोकथाम के प्रश्न पूछें।",
      "हृदय स्वास्थ्य, बचाव, परिसंचरण स्थितियों और चेतावनी संकेतों के बारे में विस्तार से जानें।",
      "हृदय दवाओं, आपातकालीन उपकरणों, रक्त और ऑक्सीजन प्रदाताओं की नमूना सूची देखें।",
      "विशेषज्ञ डॉक्टरों की प्रोफ़ाइल देखें और स्थानीय डेमो बुकिंग प्रक्रिया का अनुभव करें।",
      "आपातकालीन सहायता और इंटरैक्टिव मानचित्र के माध्यम से नजदीकी अस्पतालों की दिशा प्राप्त करें।",
      "अपने व्यक्तिगत स्वास्थ्य डैशबोर्ड में पिछले हृदय मूल्यांकन रिकॉर्ड प्रबंधित करें।",
      "स्वास्थ्य पेशेवरों के लिए अपॉइंटमेंट प्रबंधन का एक सिम्युलेटेड वर्कस्पेस पूर्वावलोकन।"
    ],
    featureLabels: ["मूल्यांकन शुरू करें", "AI पूर्वावलोकन", "और जानें", "संसाधन देखें", "डॉक्टर खोजें", "सहायता प्राप्त करें", "डैशबोर्ड खोलें", "डॉक्टर पोर्टल"],
    emergencyLabel: "आपातकालीन सहायता",
    emergencyTitle: "हर सेकंड महत्वपूर्ण है।",
    emergencyTitle2: "जानें सहायता कहाँ मिलेगी।",
    emergencyDescription: "ज़रूरत पड़ने पर आपातकालीन सहायता और स्वास्थ्य सेवाओं की जानकारी प्राप्त करें। यदि किसी में हार्ट अटैक के लक्षण हों, तो तुरंत स्थानीय आपातकालीन सेवाओं से संपर्क करें।",
    emergencyButton: "आपातकालीन सहायता प्राप्त करें",
    bottomLabel: "आपका स्वास्थ्य महत्वपूर्ण है",
    bottomTitle: "आज ही अपने हृदय स्वास्थ्य की यात्रा शुरू करें",
    bottomDescription: "HeartGuard AI देखें और अपने हृदय की देखभाल के बारे में अधिक जानकारी प्राप्त करें।",
    footerDescription: "तकनीक-सहायता प्राप्त हृदय स्वास्थ्य जागरूकता, मूल्यांकन और स्वास्थ्य सेवाओं की जानकारी।",
    quickLinks: "त्वरित लिंक",
    aboutUs: "हमारे बारे में",
    ourServices: "हमारी सेवाएँ",
    riskAssessment: "जोखिम मूल्यांकन",
    account: "खाता",
    register: "रजिस्टर करें",
    patientDashboard: "रोगी डैशबोर्ड",
    footerDisclaimer: "HeartGuard AI जानकारी और सहायता प्रदान करता है। यह पेशेवर चिकित्सा सलाह का विकल्प नहीं है।",
    rights: "सर्वाधिकार सुरक्षित।"
  }
};

function Home() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [activeHash, setActiveHash] = useState("#home");
  const navRef = useRef(null);

  const [isAuthenticated, setIsAuthenticated] = useState(() =>
    Boolean(sessionStorage.getItem("heartcareToken"))
  );

  const { language } = useTheme();

  const t = translations[language] || translations.English;

  useEffect(() => {
    const checkAuth = () => {
      setIsAuthenticated(Boolean(sessionStorage.getItem("heartcareToken")));
    };
    window.addEventListener("storage", checkAuth);
    window.addEventListener("focus", checkAuth);
    return () => {
      window.removeEventListener("storage", checkAuth);
      window.removeEventListener("focus", checkAuth);
    };
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setMenuOpen(false);
      }
    };
    const handlePointerDown = (event) => {
      if (navRef.current && !navRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("touchstart", handlePointerDown, { passive: true });
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("touchstart", handlePointerDown);
    };
  }, [menuOpen]);

  // Restore scroll reveal animations across Homepage sections & feature cards
  useEffect(() => {
    const cleanupHero = animateHeroExperience(document.querySelector(".home-page .hero"));
    const elements = Array.from(document.querySelectorAll(".home-page .reveal"));
    if (elements.length === 0) return;

    const prefersReduced =
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches ||
      document.documentElement.dataset.hcReducedMotion === "true";

    if (prefersReduced || typeof IntersectionObserver === "undefined") {
      elements.forEach((el) => el.classList.add("revealed"));
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("revealed");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: "0px 0px -24px 0px" }
    );

    const checkVisible = () => {
      const vh = window.innerHeight || document.documentElement.clientHeight;
      elements.forEach((el) => {
        if (el.classList.contains("revealed")) return;
        const rect = el.getBoundingClientRect();
        if (rect.top < vh * 0.96 && rect.bottom > 0) {
          el.classList.add("revealed");
          observer.unobserve(el);
        }
      });
    };

    elements.forEach((el) => {
      const rect = el.getBoundingClientRect();
      if (rect.top < window.innerHeight * 0.96) {
        el.classList.add("revealed");
      } else {
        observer.observe(el);
      }
    });

    window.addEventListener("scroll", checkVisible, { passive: true });
    return () => {
      cleanupHero();
      window.removeEventListener("scroll", checkVisible);
      observer.disconnect();
    };
  }, []);

  const closeMenu = () => setMenuOpen(false);
  const handleSectionClick = (hash) => {
    setActiveHash(hash);
    setMenuOpen(false);
  };
  const handleLogout = () => {
    sessionStorage.removeItem("heartcareToken");
    sessionStorage.removeItem("heartcarePatient");

    setIsAuthenticated(false);
    setMenuOpen(false);
  };
  const features = [
    { icon: Activity, link: "/assessment" },
    { icon: BrainCircuit, link: "/heart-assistant" },
    { icon: ClipboardList, link: "/health-awareness" },
    { icon: HeartHandshake, link: "/heart-resources" },
    { icon: Stethoscope, link: "/find-doctors" },
    { icon: PhoneCall, link: "/emergency" },
    { icon: Users, link: "/dashboard" },
    { icon: Hospital, link: "/doctor-dashboard" }
  ];

  const trustIcons = [ShieldCheck, BrainCircuit, HeartPulse, Activity];

  const lifelineIcons = [Pill, Syringe, Activity, Droplets, Wind, Hospital];

  const aboutIcons = [CheckCircle2, CheckCircle2, CheckCircle2];

  const primaryWords = String(t.heroTitle || "").split(/\s+/).filter(Boolean);
  const accentWords = String(t.heroTitle2 || "").split(/\s+/).filter(Boolean);

  return (
    <div className="home-page">

      {/* NAVIGATION */}
      <nav className="navbar" ref={navRef}>
        <Link to="/" className="logo" onClick={closeMenu} aria-label="HeartGuard AI">
          <BrandMark size={30} />
          <span className="home-brand-text">HeartGuard AI</span>
        </Link>

        <button
          type="button"
          className="menu-toggle"
          onClick={() => setMenuOpen(!menuOpen)}
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          aria-expanded={menuOpen}
          aria-controls="home-mobile-nav"
        >
          <span className={`hg-hamburger ${menuOpen ? "is-open" : ""}`} aria-hidden="true">
            <span className="hg-hamburger-bar" />
            <span className="hg-hamburger-bar" />
            <span className="hg-hamburger-bar" />
          </span>
        </button>

        <div id="home-mobile-nav" className={`nav-links ${menuOpen ? "active" : ""}`}>
          <a
            href="#home"
            className={activeHash === "#home" ? "is-active" : ""}
            onClick={() => handleSectionClick("#home")}
          >
            <span className="nav-item-icon" aria-hidden="true"><HomeIcon size={15} /></span>
            <span>{t.nav[0]}</span>
          </a>
          <a
            href="#about"
            className={activeHash === "#about" ? "is-active" : ""}
            onClick={() => handleSectionClick("#about")}
          >
            <span className="nav-item-icon" aria-hidden="true"><Info size={15} /></span>
            <span>{t.nav[1]}</span>
          </a>
          <a
            href="#features"
            className={activeHash === "#features" ? "is-active" : ""}
            onClick={() => handleSectionClick("#features")}
          >
            <span className="nav-item-icon" aria-hidden="true"><LayoutGrid size={15} /></span>
            <span>{t.nav[2]}</span>
          </a>
          <a
            href="#lifeline"
            className={activeHash === "#lifeline" ? "is-active" : ""}
            onClick={() => handleSectionClick("#lifeline")}
          >
            <span className="nav-item-icon" aria-hidden="true"><LifeBuoy size={15} /></span>
            <span>{t.nav[3]}</span>
          </a>
          {isAuthenticated ? (
            <>
              <Link
                to="/dashboard"
                className="nav-login"
                onClick={closeMenu}
              >
                <span className="nav-item-icon" aria-hidden="true"><LayoutDashboard size={15} /></span>
                <span>{t.dashboard}</span>
              </Link>

              <Link
                to="/profile"
                className="nav-login"
                onClick={closeMenu}
              >
                <span className="nav-item-icon" aria-hidden="true"><UserRound size={15} /></span>
                <span>{t.profile}</span>
              </Link>

              <button
                type="button"
                className="nav-register"
                onClick={handleLogout}
              >
                <span className="nav-item-icon" aria-hidden="true"><LogOut size={15} /></span>
                <span>{t.logout}</span>
              </button>
            </>
          ) : (
            <>
              <Link
                to="/login"
                className="nav-login"
                onClick={closeMenu}
              >
                <span className="nav-item-icon" aria-hidden="true"><LogIn size={15} /></span>
                <span>{t.nav[4]}</span>
              </Link>

              <Link
                to="/register"
                className="nav-register"
                onClick={closeMenu}
              >
                <span>{t.nav[5]}</span>
              </Link>
            </>
          )}
        </div>
      </nav>

      {/* HERO */}
      <section className="hero" id="home">
        <div className="hero-content">
          <h1 className="hero-headline-animated">
            <span className="hero-line">
              {primaryWords.map((word, idx) => (
                <span
                  key={`hw-${idx}`}
                  className="hero-word"
                  style={{ "--word-i": idx }}
                >
                  {word}
                </span>
              ))}
            </span>
            <span className="hero-line hero-line--accent">
              {accentWords.map((word, idx) => (
                <span
                  key={`hwa-${idx}`}
                  className="hero-word hero-word--accent"
                  style={{ "--word-i": primaryWords.length + idx }}
                >
                  {word}
                </span>
              ))}
            </span>
          </h1>

          <p>{t.heroDescription}</p>

          <div className="hero-buttons">
            <Link to="/assessment" className="primary-btn">
              {t.startAssessment}
            </Link>

            <Link to="/live-health" className="live-health-home-btn">
              <Activity size={19} aria-hidden="true" />
              {t.liveMonitoring}
            </Link>

            <a href="#features" className="secondary-btn">
              {t.explorePlatform}
            </a>
          </div>

          <div className="hero-highlights">
            {t.highlights.map((item) => (
              <div key={item}>
                <CheckCircle2 size={17} aria-hidden="true" /> {item}
              </div>
            ))}
          </div>
        </div>

        <div className="hero-image">
          <img src="/images/heart.png" alt="Heart health and medical care" />

          <div className="hero-float-card one">
            <div className="float-icon"><Activity size={21} aria-hidden="true" /></div>
            <div>
              <strong>{t.heartHealth}</strong>
              <span>{t.understandHealth}</span>
            </div>
          </div>
        </div>
      </section>

      {/* TRUST / FEATURE CAPTION STRIP */}
      <section className="trust-strip" aria-label="Platform highlights">
        <div className="trust-ticker-viewport">
          <div className="trust-ticker-track">
            <div className="trust-ticker-group">
              {trustIcons.map((Icon, index) => (
                <div className="trust-item" key={`t1-${index}`}>
                  <Icon size={15} strokeWidth={2.1} aria-hidden="true" />
                  <span>{t.trust[index]}</span>
                </div>
              ))}
            </div>
            <div className="trust-ticker-group trust-ticker-group--clone" aria-hidden="true">
              {trustIcons.map((Icon, index) => (
                <div className="trust-item" key={`t2-${index}`}>
                  <Icon size={15} strokeWidth={2.1} aria-hidden="true" />
                  <span>{t.trust[index]}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ABOUT */}
      <section className="about-section" id="about">
        <div
          className="about-cv-visual reveal reveal-left"
          role="img"
          aria-label="Animated cardiovascular pulse and ECG-inspired waveform visualization"
        >
          <div className="cv-pulse-backdrop" aria-hidden="true">
            <span className="cv-pulse-ring cv-pulse-ring--outer" />
            <span className="cv-pulse-ring cv-pulse-ring--mid" />
            <span className="cv-pulse-ring cv-pulse-ring--inner" />
          </div>

          <svg
            className="cv-waveform-svg"
            viewBox="0 0 460 220"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
            aria-hidden="true"
          >
            <defs>
              <linearGradient id="cvWaveStroke" x1="0" y1="0" x2="460" y2="0" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.22" />
                <stop offset="28%" stopColor="var(--primary)" stopOpacity="0.82" />
                <stop offset="52%" stopColor="var(--ecg-highlight, #8be5dc)" stopOpacity="1" />
                <stop offset="78%" stopColor="var(--primary)" stopOpacity="0.9" />
                <stop offset="100%" stopColor="var(--primary)" stopOpacity="0.22" />
              </linearGradient>
            </defs>

            <line x1="16" y1="118" x2="444" y2="118" className="cv-baseline-rule" />

            <path
              d="M 16 118 L 88 118 C 98 118 104 108 112 108 C 120 108 126 118 136 118 L 160 118 L 170 130 L 186 38 L 202 178 L 216 96 L 228 118 L 252 118 C 264 118 272 98 286 98 C 300 98 308 118 320 118 L 352 118 L 362 127 L 374 68 L 386 154 L 396 106 L 406 118 L 444 118"
              className="cv-wave-track"
            />

            <path
              d="M 16 118 L 88 118 C 98 118 104 108 112 108 C 120 108 126 118 136 118 L 160 118 L 170 130 L 186 38 L 202 178 L 216 96 L 228 118 L 252 118 C 264 118 272 98 286 98 C 300 98 308 118 320 118 L 352 118 L 362 127 L 374 68 L 386 154 L 396 106 L 406 118 L 444 118"
              stroke="url(#cvWaveStroke)"
              className="cv-wave-sweep"
            />

            <circle cx="186" cy="38" r="10" className="cv-qrs-halo" />
            <circle cx="186" cy="38" r="4.5" className="cv-qrs-dot" />
          </svg>
        </div>

        <div className="about-content reveal reveal-right">
          <span className="section-label">{t.aboutLabel}</span>

          <h2>
            {t.aboutTitle}
            <span> {t.aboutTitle2}</span>
          </h2>

          <p>{t.aboutP1}</p>
          <p>{t.aboutP2}</p>

          <div className="about-points">
            {t.aboutPoints.map((point, index) => {
              const Icon = aboutIcons[index];
              return (
                <div key={point}>
                  <Icon />
                  <span>{point}</span>
                </div>
              );
            })}
          </div>

          <Link to="/health-awareness" className="primary-btn">
            {t.exploreHeartGuardAI}
          </Link>
        </div>
      </section>

      {/* HEARTWISE AI */}
      <section className="ai-section">
        <div className="ai-content reveal reveal-up">
          <div className="ai-icon"><Bot size={39} /></div>
          <span className="ai-label">{t.aiLabel}</span>
          <h2>{t.aiTitle}</h2>
          <p>{t.aiDescription}</p>

          <Link to="/heart-assistant" className="ai-button">
            {t.exploreAI}
          </Link>

          <div className="ai-disclaimer">
            <ShieldCheck size={16} />
            {t.aiDisclaimer}
          </div>
        </div>
      </section>

      {/* LIFELINE */}
      <section className="lifeline-section" id="lifeline">
        <div className="lifeline-content">
          <div className="lifeline-text reveal reveal-left">
            <span className="section-label">{t.lifelineLabel}</span>

            <h2>
              {t.lifelineTitle}
              <span> {t.lifelineTitle2}</span>
            </h2>

            <p>{t.lifelineDescription}</p>

            <div className="lifeline-categories">
              {lifelineIcons.map((Icon, index) => (
                <div className="lifeline-category" key={index}>
                  <Icon />
                  <span>{t.lifelineCategories[index]}</span>
                </div>
              ))}
            </div>

            <Link to="/heart-resources" className="lifeline-button">
              {t.lifelineButton}
            </Link>

            <small className="lifeline-note">{t.lifelineNote}</small>
          </div>

          <div className="lifeline-visual reveal reveal-right">
            <div className="lifeline-orbit-stage">
              <div className="lifeline-orbit lifeline-orbit-one" aria-hidden="true"></div>
              <div className="lifeline-orbit lifeline-orbit-two" aria-hidden="true"></div>

              <div className="lifeline-main-icon">
                <HeartPulse size={88} strokeWidth={1.6} />
              </div>
            </div>

            <div className="lifeline-panel-caption">
              <span>HEARTGUARD AI LIFELINE</span>
              <strong>{t.lifelineCaption}</strong>
              <small>{t.lifelineSubcaption}</small>
            </div>

            <div className="lifeline-float one"><Pill /></div>
            <div className="lifeline-float two"><Syringe /></div>
            <div className="lifeline-float three"><Droplets /></div>
            <div className="lifeline-float four"><Wind /></div>
          </div>
        </div>
      </section>

      {/* FEATURES / SERVICES */}
      <section className="features-section" id="features">
        <div className="section-heading reveal reveal-up">
          <span className="section-label">{t.services}</span>
          <h2>
            {t.featuresTitle} {t.featuresTitle2}
          </h2>
          <p>{t.featuresDescription}</p>
        </div>

        <div className="features-grid">
          {features.map((feature, index) => {
            const Icon = feature.icon;

            return (
              <Link
                to={feature.link}
                className="feature-card reveal reveal-card"
                key={feature.link}
                style={{ "--delay": `${index * 100}ms` }}
                aria-label={t.featureTitles[index]}
                {...getRippleProps()}
              >
                <div className="feature-icon" aria-hidden="true"><Icon size={27} /></div>
                <h3>{t.featureTitles[index]}</h3>
                <p>{t.featureDescriptions[index]}</p>
              </Link>
            );
          })}
        </div>
      </section>

      {/* EMERGENCY */}
      <section className="emergency-section">
        <div className="emergency-content reveal reveal-zoom">
          <div className="emergency-icon"><PhoneCall size={34} /></div>
          <span>{t.emergencyLabel}</span>

          <h2>
            {t.emergencyTitle}
            <br />
            {t.emergencyTitle2}
          </h2>

          <p>{t.emergencyDescription}</p>

          <Link to="/emergency" className="emergency-button">
            {t.emergencyButton}
          </Link>
        </div>
      </section>

      {/* BOTTOM CTA */}
      {!isAuthenticated && (
        <section className="bottom-cta reveal reveal-up">
          <span className="section-label">{t.bottomLabel}</span>
          <h2>{t.bottomTitle}</h2>
          <p>{t.bottomDescription}</p>

          <Link to="/register" className="primary-btn">
            {t.nav[5]}
          </Link>
        </section>
      )}

      {/* FOOTER */}
      <footer className="footer">
        <div className="footer-content">
          <div className="footer-brand">
            <Link to="/" className="footer-logo">
              <HeartPulse size={29} />
              HeartGuard AI
            </Link>

            <p>{t.footerDescription}</p>
          </div>

          <div>
            <h4>{t.quickLinks}</h4>
            <Link to="/">{t.nav[0]}</Link>
            <a href="#about">{t.aboutUs}</a>
            <a href="#features">{t.nav[2]}</a>
            <Link to="/heart-resources">{t.nav[3]}</Link>
          </div>

          <div>
            <h4>{t.ourServices}</h4>
            <Link to="/assessment">{t.riskAssessment}</Link>
            <Link to="/heart-assistant">HeartWise AI</Link>
            <Link to="/health-awareness">{t.nav[1]}</Link>
            <Link to="/find-doctors">{t.featureLabels[4]}</Link>
          </div>

          <div>
            <h4>{t.account}</h4>
            {!isAuthenticated ? (
              <>
                <Link to="/login">{t.nav[4]}</Link>
                <Link to="/register">{t.register}</Link>
              </>
            ) : (
              <>
                <Link to="/profile">{t.profile}</Link>
                <button
                  type="button"
                  className="footer-link-btn"
                  onClick={handleLogout}
                >
                  {t.logout}
                </button>
              </>
            )}
            <Link to="/dashboard">{t.patientDashboard}</Link>
            <Link to="/emergency">{t.emergencyLabel}</Link>
          </div>
        </div>

        <div className="footer-bottom">
          <p>
            © {new Date().getFullYear()} HeartGuard AI. {t.rights}
          </p>
          <p>{t.footerDisclaimer}</p>
        </div>
      </footer>
    </div>
  );
}

export default Home;
