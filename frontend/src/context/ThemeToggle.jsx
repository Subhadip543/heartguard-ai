import { Sun, Moon } from "lucide-react";
import { useTheme } from "./useTheme";

function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";
  const nextLabel = isDark ? "Switch to light theme" : "Switch to dark theme";

  return (
    <button
      type="button"
      className={`global-theme-toggle ${isDark ? "is-dark" : "is-light"}`}
      onClick={(e) => toggleTheme(e)}
      data-theme-mode={theme}
      aria-pressed={isDark}
      aria-label={`${isDark ? "Dark" : "Light"} theme active. ${nextLabel}`}
      title={nextLabel}
    >
      {isDark ? (
        <Moon size={20} strokeWidth={2} aria-hidden="true" />
      ) : (
        <Sun size={20} strokeWidth={2} aria-hidden="true" />
      )}
    </button>
  );
}

export default ThemeToggle;
