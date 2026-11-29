
import { useEffect, useState } from "react";
import { flushSync } from "react-dom";
import ThemeContext from "./ThemeContext";

function ThemeProvider({ children }) {
  // Load saved theme — default to dark mode for new visitors, preserving existing light choices
  const [theme, setTheme] = useState(() => {
    try {
      const savedTheme = localStorage.getItem("heartcare-theme");
      if (savedTheme === "light" || savedTheme === "dark") {
        return savedTheme;
      }
      return "dark";
    } catch {
      return "dark";
    }
  });

  // Load saved language
  const [language, setLanguage] = useState(() => {
    return localStorage.getItem("hc-language") || "English";
  });

  // Load saved text size
  const [fontSize, setFontSize] = useState(() => {
    const savedSize = localStorage.getItem("hc-font-size");

    const validSizes = ["small", "normal", "large", "extra-large"];

    return validSizes.includes(savedSize) ? savedSize : "normal";
  });

  // Apply and save theme globally
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    const metaTheme = document.querySelector('meta[name="theme-color"]');
    if (metaTheme) {
      metaTheme.setAttribute("content", theme === "light" ? "#f8fafc" : "#070b12");
    }
    try {
      localStorage.setItem("heartcare-theme", theme);
    } catch {
      // Ignore storage write failure in restricted browser contexts
    }
  }, [theme]);

  // Apply and save language globally
  useEffect(() => {
    const root = document.documentElement;

    const languageCodes = {
      English: "en",
      Hindi: "hi",
      Bengali: "bn"
    };

    root.lang = languageCodes[language] || "en";
    root.dataset.hcLanguage = language;

    localStorage.setItem("hc-language", language);
  }, [language]);

  // Apply and save text size globally
  useEffect(() => {
    const root = document.documentElement;

    root.dataset.hcFontSize = fontSize;

    localStorage.setItem("hc-font-size", fontSize);
  }, [fontSize]);

  // Toggle light and dark mode with corner-origin View Transitions circular wave
  const toggleTheme = (originOrEvent) => {
    const nextTheme = theme === "light" ? "dark" : "light";
    const root = document.documentElement;
    const reducedMotion =
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches ||
      root.dataset.hcReducedMotion === "true";

    if (reducedMotion || typeof document.startViewTransition !== "function") {
      setTheme(nextTheme);
      return;
    }

    const vw = window.innerWidth || root.clientWidth || 1024;
    const vh = window.innerHeight || root.clientHeight || 768;

    let originX = vw - 36;
    let originY = vh - 36;

    if (
      originOrEvent &&
      typeof originOrEvent.clientX === "number" &&
      typeof originOrEvent.clientY === "number" &&
      (originOrEvent.clientX > 0 || originOrEvent.clientY > 0)
    ) {
      originX = originOrEvent.clientX;
      originY = originOrEvent.clientY;
    } else if (originOrEvent?.currentTarget?.getBoundingClientRect) {
      const rect = originOrEvent.currentTarget.getBoundingClientRect();
      originX = rect.left + rect.width / 2;
      originY = rect.top + rect.height / 2;
    }

    const endRadius = Math.hypot(
      Math.max(originX, vw - originX),
      Math.max(originY, vh - originY)
    );

    root.style.setProperty("--hg-theme-x", `${Math.round(originX)}px`);
    root.style.setProperty("--hg-theme-y", `${Math.round(originY)}px`);
    root.style.setProperty("--hg-theme-r", `${Math.ceil(endRadius)}px`);
    root.classList.add("hg-theme-transitioning");

    try {
      const transition = document.startViewTransition(() => {
        flushSync(() => {
          setTheme(nextTheme);
        });
        root.setAttribute("data-theme", nextTheme);
        try {
          localStorage.setItem("heartcare-theme", nextTheme);
        } catch {
          // Ignore storage error
        }
      });

      transition.finished.finally(() => {
        root.classList.remove("hg-theme-transitioning");
      });
    } catch {
      root.classList.remove("hg-theme-transitioning");
      setTheme(nextTheme);
    }
  };

  // All globally available settings
  const value = {
    theme,
    setTheme,
    toggleTheme,

    language,
    setLanguage,

    fontSize,
    setFontSize,

    // Alternative name for easier use
    textSize: fontSize,
    setTextSize: setFontSize
  };

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  );
}

export default ThemeProvider;
