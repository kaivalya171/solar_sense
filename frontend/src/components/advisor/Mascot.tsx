export type MascotMood = "idle" | "thinking" | "happy";

/**
 * Watt — the SolarSense rooftop-panel buddy mascot.
 */
export function WattMascot({
  size = 52,
  mood = "idle",
  className = "",
}: {
  size?: number;
  mood?: MascotMood;
  className?: string;
}) {
  const isThinking = mood === "thinking";
  const isHappy = mood === "happy";

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 80 80"
      fill="none"
      aria-hidden="true"
      className={`ss-watt ${isThinking ? "ss-watt-thinking" : ""} ${isHappy ? "ss-watt-happy" : ""} ${className}`.trim()}
    >
      {/* Peeking warm sun + minimal rays behind right shoulder */}
      <g className="ss-watt-sun">
        <circle cx="62" cy="19" r="12" fill="#FF9C5F" opacity="0.32" />
        <circle cx="62" cy="19" r="8" fill="#FF9C5F" stroke="#EB4203" strokeWidth="1.8" />
        <path
          d="M62 6.5V9.5M74.5 19H71.5M71 10L69 12M71 28L69 26"
          stroke="#EB4203"
          strokeWidth="1.9"
          strokeLinecap="round"
        />
      </g>

      {/* Soft ground shadow */}
      <ellipse cx="40" cy="73" rx="20" ry="3.4" fill="#2C241B" opacity="0.18" />

      {/* Teal grid-plug left arm & waving right arm */}
      <g className="ss-watt-arm-left">
        <path d="M16 49C9.5 49 7.5 54.5 11 58" stroke="#2C241B" strokeWidth="3.4" strokeLinecap="round" />
        <circle cx="11" cy="58.5" r="3.4" fill="#00CEC8" stroke="#2C241B" strokeWidth="1.8" />
      </g>
      <g className="ss-watt-arm-right">
        <path d="M64 46.5C70.5 43.5 73 36.5 69.5 32" stroke="#2C241B" strokeWidth="3.4" strokeLinecap="round" />
        <circle cx="69.3" cy="31.5" r="3.6" fill="#FCEFC3" stroke="#2C241B" strokeWidth="1.9" />
      </g>

      {/* Cute sturdy boots */}
      <rect x="24.5" y="65.5" width="10" height="6" rx="3" fill="#2C241B" />
      <rect x="45.5" y="65.5" width="10" height="6" rx="3" fill="#2C241B" />

      {/* Rounded cream house-cube body with warm belly shade */}
      <rect x="16" y="29" width="48" height="37" rx="14" fill="#FCEFC3" stroke="#2C241B" strokeWidth="2.6" />
      <path d="M20 56.5C20 61 24 64.5 29.5 64.5H50.5C56 64.5 60 61 60 56.5V58.5C60 63 55.8 65.5 50.5 65.5H29.5C24.2 65.5 20 63 20 58.5V56.5Z" fill="#F2DF9F" />

      {/* Slanted solar-panel roof cap with antenna beacon, teal PV grid & lightning crest */}
      <g className="ss-watt-cap">
        <line x1="40" y1="8" x2="40" y2="14.5" stroke="#2C241B" strokeWidth="2.4" strokeLinecap="round" />
        <circle cx="40" cy="6.8" r="3.8" fill="#00CEC8" stroke="#2C241B" strokeWidth="1.8" className="ss-watt-beacon" />

        <polygon
          points="8.5,32.5 40,12 71.5,29.5 66,37 40,22.5 13.5,39.5"
          fill="#2C241B"
          stroke="#2C241B"
          strokeWidth="2.2"
          strokeLinejoin="round"
        />
        {/* Teal PV cell ribs */}
        <line x1="24" y1="24" x2="27" y2="32.5" stroke="#00CEC8" strokeWidth="2.1" strokeLinecap="round" />
        <line x1="40" y1="14.5" x2="40" y2="22.5" stroke="#00CEC8" strokeWidth="2.1" strokeLinecap="round" />
        <line x1="56" y1="22.5" x2="53" y2="30.5" stroke="#00CEC8" strokeWidth="2.1" strokeLinecap="round" />
        <line x1="16" y1="29.5" x2="40" y2="18.8" stroke="#00CEC8" strokeWidth="1.35" opacity="0.78" />
        <line x1="40" y1="18.8" x2="63.5" y2="28" stroke="#00CEC8" strokeWidth="1.35" opacity="0.78" />
        {/* Tiny energy spark crest at roof peak */}
        <polygon points="40.5,14.5 37.8,19 40,19 38.8,22.2 42.3,17.8 40,17.8" fill="#FF9C5F" />
      </g>

      {/* Rosy peach cheeks */}
      <ellipse cx="24.5" cy="49.5" rx="3.9" ry="2.4" fill="#FF9C5F" opacity="0.8" />
      <ellipse cx="55.5" cy="49.5" rx="3.9" ry="2.4" fill="#FF9C5F" opacity="0.8" />

      {/* Face expression */}
      {isThinking ? (
        <g>
          <path d="M25.5 39.5L32.5 41.5" stroke="#2C241B" strokeWidth="2.2" strokeLinecap="round" />
          <path d="M54.5 39.5L47.5 41.5" stroke="#2C241B" strokeWidth="2.2" strokeLinecap="round" />
          <circle cx="29.5" cy="48" r="2.9" fill="#EB4203" className="ss-watt-tdot ss-watt-tdot-1" />
          <circle cx="40" cy="48" r="2.9" fill="#00CEC8" className="ss-watt-tdot ss-watt-tdot-2" />
          <circle cx="50.5" cy="48" r="2.9" fill="#EB4203" className="ss-watt-tdot ss-watt-tdot-3" />
        </g>
      ) : (
        <g className="ss-watt-face">
          {/* Expressive brows */}
          <path d="M25 38.5Q29.5 35.8 33.8 38.5" stroke="#2C241B" strokeWidth="2.1" strokeLinecap="round" />
          <path d="M46.2 38.5Q50.5 35.8 55 38.5" stroke="#2C241B" strokeWidth="2.1" strokeLinecap="round" />

          {/* Sparkling eyes */}
          <g className="ss-watt-eyes">
            <circle cx="29.5" cy="45" r="3.9" fill="#2C241B" />
            <circle cx="50.5" cy="45" r="3.9" fill="#2C241B" />
            <circle cx="30.9" cy="43.5" r="1.35" fill="#FFFFFF" />
            <circle cx="51.9" cy="43.5" r="1.35" fill="#FFFFFF" />
          </g>

          {/* Coral smile */}
          {isHappy ? (
            <path d="M33 51Q40 58.2 47 51" stroke="#EB4203" strokeWidth="2.8" strokeLinecap="round" fill="none" />
          ) : (
            <path d="M34 51.5Q40 56.5 46 51.5" stroke="#EB4203" strokeWidth="2.6" strokeLinecap="round" fill="none" />
          )}
        </g>
      )}

      {/* Mini teal battery-charge bar badge on belly */}
      <g transform="translate(31.5, 57)">
        <rect x="0" y="0" width="17" height="5.6" rx="2.8" fill="#2C241B" opacity="0.92" />
        <rect x="2.2" y="1.5" width="3.6" height="2.6" rx="0.9" fill="#00CEC8" />
        <rect x="6.7" y="1.5" width="3.6" height="2.6" rx="0.9" fill="#00CEC8" />
        <rect x="11.2" y="1.5" width="3.6" height="2.6" rx="0.9" fill="#FF9C5F" />
      </g>
    </svg>
  );
}
