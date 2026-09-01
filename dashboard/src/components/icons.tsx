/* Inline icon set ported from the design mockup (17px stroke icons) */
interface IconProps {
  size?: number;
}

const base = (size: number) => ({
  width: size,
  height: size,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.8,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
});

export const IconGrid = ({ size = 17 }: IconProps) => (
  <svg {...base(size)}>
    <rect x="3" y="3" width="8" height="8" rx="1.5" /><rect x="13" y="3" width="8" height="5" rx="1.5" />
    <rect x="13" y="10" width="8" height="11" rx="1.5" /><rect x="3" y="13" width="8" height="8" rx="1.5" />
  </svg>
);

export const IconCube = ({ size = 17 }: IconProps) => (
  <svg {...base(size)}>
    <path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z" /><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5" />
  </svg>
);

export const IconWarn = ({ size = 17 }: IconProps) => (
  <svg {...base(size)}>
    <path d="M10.3 4.2L2.9 17a2 2 0 001.7 3h14.8a2 2 0 001.7-3L13.7 4.2a2 2 0 00-3.4 0z" />
    <path d="M12 9.5v4.5" /><circle cx="12" cy="17" r=".5" fill="currentColor" />
  </svg>
);

export const IconGraph = ({ size = 17 }: IconProps) => (
  <svg {...base(size)}>
    <circle cx="5" cy="12" r="2.4" /><circle cx="19" cy="5" r="2.4" /><circle cx="19" cy="19" r="2.4" />
    <path d="M7.2 10.8L16.8 6.1M7.2 13.2l9.6 4.7" />
  </svg>
);

export const IconGauge = ({ size = 17 }: IconProps) => (
  <svg {...base(size)}>
    <path d="M4 17a8 8 0 1116 0" /><path d="M12 13l4.2-3.4" /><circle cx="12" cy="14" r="1.3" fill="currentColor" />
  </svg>
);

export const IconDoc = ({ size = 17 }: IconProps) => (
  <svg {...base(size)}>
    <path d="M13 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V9l-6-6z" />
    <path d="M13 3v6h6M9 14h6M9 17h4" />
  </svg>
);

export const IconChat = ({ size = 17 }: IconProps) => (
  <svg {...base(size)}>
    <path d="M21 12a8 8 0 01-8 8H5l-2 2V12a9 9 0 019-9 8 8 0 019 9z" />
    <path d="M9 11h.01M13 11h.01M17 11h.01" />
  </svg>
);

export const IconGear = ({ size = 17 }: IconProps) => (
  <svg {...base(size)}>
    <circle cx="12" cy="12" r="3" />
    <path d="M19.4 15a1.7 1.7 0 00.3 1.9l.1.1a2 2 0 11-2.9 2.9l-.1-.1a1.7 1.7 0 00-1.9-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.2a1.7 1.7 0 00-1-1.5 1.7 1.7 0 00-1.9.3l-.1.1a2 2 0 11-2.9-2.9l.1-.1a1.7 1.7 0 00.3-1.9 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.2a1.7 1.7 0 001.5-1 1.7 1.7 0 00-.3-1.9l-.1-.1a2 2 0 112.9-2.9l.1.1a1.7 1.7 0 001.9.3h.1a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.2a1.7 1.7 0 001 1.5h.1a1.7 1.7 0 001.9-.3l.1-.1a2 2 0 112.9 2.9l-.1.1a1.7 1.7 0 00-.3 1.9v.1a1.7 1.7 0 001.5 1h.2a2 2 0 110 4h-.2a1.7 1.7 0 00-1.5 1z" />
  </svg>
);

export const IconSearch = ({ size = 14 }: IconProps) => (
  <svg {...base(size)} strokeWidth={2}>
    <circle cx="11" cy="11" r="7" /><path d="M20 20l-3.5-3.5" />
  </svg>
);

export const IconBell = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}>
    <path d="M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9" /><path d="M13.7 21a2 2 0 01-3.4 0" />
  </svg>
);

export const IconMoon = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}>
    <path d="M21 12.8A9 9 0 1111.2 3 7 7 0 0021 12.8z" />
  </svg>
);

export const IconChevronDown = ({ size = 12 }: IconProps) => (
  <svg {...base(size)} strokeWidth={2.2}>
    <path d="M6 9l6 6 6-6" />
  </svg>
);

export const IconCheck = ({ size = 17 }: IconProps) => (
  <svg {...base(size)} strokeWidth={2}>
    <path d="M20 6L9 17l-5-5" />
  </svg>
);

export const IconCheckCircle = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}>
    <path d="M22 11.1V12a10 10 0 11-5.9-9.1" /><path d="M22 4L12 14l-3-3" />
  </svg>
);

export const IconArrowRight = ({ size = 17 }: IconProps) => (
  <svg {...base(size)} strokeWidth={2}>
    <path d="M5 12h13M13 6l6 6-6 6" />
  </svg>
);

export const IconInfo = ({ size = 17 }: IconProps) => (
  <svg {...base(size)} strokeWidth={2}>
    <circle cx="12" cy="12" r="9" /><path d="M12 8v5M12 16.5h.01" />
  </svg>
);

export const IconDownload = ({ size = 14 }: IconProps) => (
  <svg {...base(size)} strokeWidth={2}>
    <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3" />
  </svg>
);

export const IconList = ({ size = 17 }: IconProps) => (
  <svg {...base(size)} strokeWidth={2}>
    <circle cx="4.5" cy="6" r="1" fill="currentColor" stroke="none" />
    <circle cx="4.5" cy="12" r="1" fill="currentColor" stroke="none" />
    <circle cx="4.5" cy="18" r="1" fill="currentColor" stroke="none" />
    <path d="M9 6h11M9 12h11M9 18h11" />
  </svg>
);

export const IconShield = ({ size = 14 }: IconProps) => (
  <svg {...base(size)} strokeWidth={2}>
    <path d="M12 3l7 3v6c0 4.6-3 8.4-7 9-4-.6-7-4.4-7-9V6l7-3z" />
    <path d="M9 12l2 2 4-4" />
  </svg>
);

export const IconRobot = ({ size = 20 }: IconProps) => (
  <svg {...base(size)} strokeWidth={1.7}>
    <rect x="5" y="8.5" width="14" height="10" rx="3" />
    <path d="M12 8.5V5.5" /><circle cx="12" cy="4.2" r="1.2" fill="currentColor" stroke="none" />
    <circle cx="9.4" cy="12.8" r="1.25" fill="currentColor" stroke="none" />
    <circle cx="14.6" cy="12.8" r="1.25" fill="currentColor" stroke="none" />
    <path d="M9.6 15.8h4.8" /><path d="M5 12.5H3.2M20.8 12.5H19" />
  </svg>
);
