/**
 * Shared HeartGuard AI Brand Mark — consistent green-teal cardiac emblem
 * used across Homepage, Desktop Sidebar, Mobile Top Bar, and Auth Header.
 */
export default function BrandMark({ size = 22, className = "" }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`hg-brand-mark ${className}`.trim()}
      aria-hidden="true"
    >
      <path
        d="M16 27.6C15.55 27.6 15.1 27.44 14.74 27.12C8.4 21.55 4.25 17.56 4.25 12.15C4.25 8.18 7.36 5.15 11.2 5.15C13.38 5.15 15.14 6.18 16 7.45C16.86 6.18 18.62 5.15 20.8 5.15C24.64 5.15 27.75 8.18 27.75 12.15C27.75 17.56 23.6 21.55 17.26 27.12C16.9 27.44 16.45 27.6 16 27.6Z"
        stroke="currentColor"
        strokeWidth="2.35"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M8.4 15.1H11.6L13.5 11.2L16.35 19.3L18.5 14.3L20 15.1H23.6"
        stroke="currentColor"
        strokeWidth="2.15"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
