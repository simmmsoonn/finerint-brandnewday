/** Drawings from the approved design. */
import type { Goal } from "@/api/types";

export const Logo = () => (
  <svg width="37" height="26" aria-hidden viewBox="526 314 480 342"><defs><linearGradient id="fha" gradientUnits="userSpaceOnUse" x1="600" y1="470" x2="985" y2="340"><stop offset="0" stopColor="#ff8a0a"/><stop offset=".5" stopColor="#fe8208"/><stop offset="1" stopColor="#fe6b07"/></linearGradient><linearGradient id="fhb" gradientUnits="userSpaceOnUse" x1="680" y1="428" x2="640" y2="560"><stop offset="0" stopColor="#dc4202"/><stop offset=".55" stopColor="#f55604"/><stop offset="1" stopColor="#fe6a09"/></linearGradient></defs><path fill="url(#fhb)" d="M583 510C606 458 662 428 728 427L669 596C657 629 632 650 599 650H535Q532 650 533 646Z"/><path fill="url(#fha)" d="M583 510L625 397C644 349 687 320 736 320H998Q1001 320 1000 323L980 362C960 402 930 427.500 888 427.500H728C662 428 606 458 583 510Z"/><path fill="#fe6b08" d="M706 524C718 492 743 474 776 474H925Q928 474 927 477L918 501C904 538 873 563 836 563H696Q693 563 694 560Z"/></svg>
);

const GOAL_PATHS: Record<Goal, string> = {
  lender: "M3 9.5 12 4l9 5.5M4 9.5h16M6 9.5V17M10 9.5V17M14 9.5V17M18 9.5V17M4 17h16M3 20h18",
  startup: "M12 21v-9M12 12c0-4-3-6-7-6 0 4 3 6 7 6zM12 10c0-4 3-6 7-6 0 4-3 6-7 6z",
  equity: "M4 4v16h16M7.500 15l4-5 3 3 5-7",
};

export const GoalIcon = ({ goal, size = 30 }: { goal: Goal; size?: number }) => (
  <svg className="icon" width={size} height={size} viewBox="0 0 24 24" aria-hidden>
    <path d={GOAL_PATHS[goal]} />
  </svg>
);

/** A sheet of paper with the kind of file on it: PDF, DOC, XLS, PPT, WEB or DATA. While the file is on its way, a turning circle stands in its place. */
export const FileIcon = ({ kind, loading = false }: { kind: string; loading?: boolean }) =>
  loading ? <span className="floading" aria-hidden /> : <Sheet kind={kind} />;

const Sheet = ({ kind }: { kind: string }) => (
  <svg className="ficon" viewBox="0 0 24 30" width="29" height="36" aria-hidden>
    <path d="M3 1h12l8 8v18a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V3a2 2 0 0 1 2-2z" />
    <path d="M15 1v8h8" />
    <text x="12" y="22" style={kind.length > 3 ? { fontSize: 7 } : undefined}>
      {kind}
    </text>
  </svg>
);

export const Cross = () => (
  <svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden>
    <path d="M1.5 1.5l9 9M10.5 1.5l-9 9" />
  </svg>
);

export const Tick = () => (
  <svg className="tick" width="22" height="22" viewBox="0 0 22 22" aria-hidden>
    <circle cx="11" cy="11" r="11" fill="#22633d" />
    <path d="M6 11.5l3.5 3.5L16 8" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

export const GoogleIcon = () => (
  <svg width="26" height="26" viewBox="0 0 48 48" aria-hidden><path fill="#EA4335" d="M24 9.500c3.540 0 6.710 1.220 9.210 3.600l6.850-6.850C35.900 2.380 30.470 0 24 0 14.620 0 6.510 5.380 2.560 13.220l7.980 6.190C12.430 13.720 17.740 9.500 24 9.500z"/><path fill="#4285F4" d="M46.980 24.550c0-1.570-.150-3.090-.380-4.550H24v9.020h12.940c-.580 2.960-2.260 5.480-4.780 7.180l7.730 6c4.510-4.180 7.090-10.360 7.090-17.650z"/><path fill="#FBBC05" d="M10.530 28.590c-.480-1.450-.760-2.990-.760-4.590s.270-3.140.760-4.590l-7.980-6.190C.920 16.460 0 20.120 0 24c0 3.880.920 7.540 2.560 10.780l7.970-6.190z"/><path fill="#34A853" d="M24 48c6.480 0 11.930-2.130 15.890-5.810l-7.730-6c-2.150 1.450-4.920 2.300-8.160 2.300-6.260 0-11.570-4.220-13.470-9.910l-7.980 6.190C6.510 42.620 14.620 48 24 48z"/></svg>
);

/** The still pixel magnifying glass beside "Thinking". */
export const PixelGlass = () => (
  <svg className="glass" width="26" height="28" viewBox="0 0 13 14" shapeRendering="crispEdges" aria-hidden><path fill="#17120f" d="M3 0h4v1h-4zM1 1h2v1h-2zM7 1h2v1h-2zM1 2h1v1h-1zM8 2h1v1h-1zM0 3h1v1h-1zM9 3h1v1h-1zM0 4h1v1h-1zM9 4h1v1h-1zM0 5h1v1h-1zM9 5h1v1h-1zM0 6h1v1h-1zM9 6h1v1h-1zM1 7h1v1h-1zM8 7h1v1h-1zM1 8h2v1h-2zM7 8h3v1h-3zM3 9h5v1h-5zM10 9h1v1h-1zM7 10h1v1h-1zM11 10h1v1h-1zM8 11h1v1h-1zM12 11h1v1h-1zM9 12h1v1h-1zM12 12h1v1h-1zM10 13h2v1h-2z"/><path fill="#8d919c" d="M3 1h4v1h-4zM2 2h1v1h-1zM7 2h1v1h-1zM1 3h1v1h-1zM8 3h1v1h-1zM1 4h1v1h-1zM8 4h1v1h-1zM1 5h1v1h-1zM8 5h1v1h-1zM1 6h1v1h-1zM8 6h1v1h-1zM2 7h1v1h-1zM7 7h1v1h-1zM3 8h4v1h-4z"/><path fill="#cfeaf6" d="M3 2h4v1h-4zM2 3h1v1h-1zM4 3h4v1h-4zM2 4h1v1h-1zM4 4h4v1h-4zM2 5h5v1h-5zM2 6h4v1h-4zM3 7h2v1h-2z"/><path fill="#a9d3e6" d="M7 5h1v1h-1zM6 6h2v1h-2zM5 7h2v1h-2z"/><path fill="#ffffff" d="M3 3h1v1h-1zM3 4h1v1h-1z"/><path fill="#9a5b1e" d="M9 9h1v1h-1zM8 10h1v1h-1zM10 10h1v1h-1zM9 11h1v1h-1zM11 11h1v1h-1zM10 12h2v1h-2z"/><path fill="#c98443" d="M8 9h1v1h-1zM9 10h1v1h-1zM10 11h1v1h-1z"/></svg>
);

/** The duck in a lifebuoy, for the "Something went wrong" screen. */
export const RingDuck = () => (
  <svg className="ringduck" width="111" height="81" viewBox="-3 4 37 27" shapeRendering="crispEdges" role="img" aria-label="A pixel duck in a lifebuoy"><path fill="#17120f" d="M11 5h9v1h-9zM10 6h2v1h-2zM19 6h2v1h-2zM9 7h2v1h-2zM20 7h3v1h-3zM8 8h2v1h-2zM22 8h1v1h-1zM7 9h2v1h-2zM22 9h2v1h-2zM6 10h6v1h-6zM19 10h5v1h-5zM6 11h1v1h-1zM10 11h2v1h-2zM14 11h4v1h-4zM21 11h4v1h-4zM6 12h1v1h-1zM10 12h2v1h-2zM13 12h1v1h-1zM18 12h1v1h-1zM21 12h2v1h-2zM24 12h1v1h-1zM6 13h1v1h-1zM12 13h8v1h-8zM24 13h1v1h-1zM6 14h1v1h-1zM12 14h1v1h-1zM19 14h1v1h-1zM24 14h1v1h-1zM3 15h4v1h-4zM13 15h6v1h-6zM24 15h4v1h-4zM2 16h2v1h-2zM6 16h1v1h-1zM24 16h1v1h-1zM27 16h2v1h-2zM1 17h2v1h-2zM6 17h1v1h-1zM24 17h1v1h-1zM28 17h2v1h-2zM1 18h1v1h-1zM5 18h2v1h-2zM24 18h2v1h-2zM29 18h1v1h-1zM1 19h1v1h-1zM5 19h2v1h-2zM24 19h2v1h-2zM29 19h1v1h-1zM1 20h2v1h-2zM6 20h3v1h-3zM22 20h3v1h-3zM28 20h2v1h-2zM1 21h3v1h-3zM6 21h1v1h-1zM8 21h1v1h-1zM22 21h1v1h-1zM24 21h1v1h-1zM27 21h3v1h-3zM0 22h1v1h-1zM5 22h2v1h-2zM24 22h2v1h-2zM30 22h1v1h-1zM-1 23h1v1h-1zM6 23h3v1h-3zM22 23h3v1h-3zM31 23h1v1h-1zM-2 24h1v1h-1zM9 24h13v1h-13zM32 24h1v1h-1zM-2 25h1v1h-1zM32 25h1v1h-1zM-1 26h1v1h-1zM31 26h1v1h-1zM-1 27h2v1h-2zM30 27h2v1h-2zM1 28h2v1h-2zM28 28h2v1h-2zM3 29h4v1h-4zM24 29h4v1h-4zM7 30h17v1h-17z"/><path fill="#ffe42b" d="M12 6h6v1h-6zM11 7h8v1h-8zM10 8h11v1h-11zM9 9h12v1h-12zM12 10h7v1h-7zM7 11h1v1h-1zM12 11h2v1h-2zM18 11h1v1h-1zM7 12h1v1h-1zM12 12h1v1h-1zM7 13h5v1h-5zM20 13h3v1h-3zM7 14h5v1h-5zM20 14h3v1h-3zM7 15h6v1h-6zM19 15h4v1h-4zM4 16h1v1h-1zM7 16h16v1h-16zM25 16h1v1h-1zM3 17h2v1h-2zM7 17h16v1h-16zM26 17h1v1h-1zM2 18h2v1h-2zM7 18h16v1h-16zM26 18h2v1h-2zM3 19h1v1h-1zM7 19h16v1h-16zM26 19h2v1h-2zM4 20h1v1h-1zM9 20h13v1h-13zM25 20h2v1h-2zM7 21h1v1h-1zM9 21h13v1h-13zM7 22h16v1h-16zM9 23h13v1h-13z"/><path fill="#f2c81c" d="M18 6h1v1h-1zM19 7h1v1h-1zM21 8h1v1h-1zM21 9h1v1h-1zM23 12h1v1h-1zM23 13h1v1h-1zM23 14h1v1h-1zM23 15h1v1h-1zM5 16h1v1h-1zM23 16h1v1h-1zM26 16h1v1h-1zM5 17h1v1h-1zM23 17h1v1h-1zM25 17h1v1h-1zM27 17h1v1h-1zM4 18h1v1h-1zM23 18h1v1h-1zM28 18h1v1h-1zM2 19h1v1h-1zM4 19h1v1h-1zM23 19h1v1h-1zM28 19h1v1h-1zM3 20h1v1h-1zM5 20h1v1h-1zM27 20h1v1h-1zM4 21h2v1h-2zM23 21h1v1h-1zM25 21h2v1h-2zM23 22h1v1h-1z"/><path fill="#ffa545" d="M14 12h4v1h-4zM13 14h6v1h-6z"/><path fill="#ffffff" d="M8 11h2v1h-2zM19 11h2v1h-2zM8 12h2v1h-2zM19 12h2v1h-2zM1 22h1v1h-1zM29 22h1v1h-1zM0 23h2v1h-2zM29 23h2v1h-2zM-1 24h3v1h-3zM6 24h3v1h-3zM22 24h3v1h-3zM29 24h3v1h-3zM6 25h6v1h-6zM19 25h6v1h-6zM6 26h6v1h-6zM19 26h6v1h-6zM9 27h2v1h-2zM20 27h2v1h-2z"/><path fill="#d8d3c6" d="M-1 25h2v1h-2zM30 25h2v1h-2zM0 26h1v1h-1zM30 26h1v1h-1zM5 27h4v1h-4zM22 27h4v1h-4zM5 28h6v1h-6zM20 28h6v1h-6zM7 29h4v1h-4zM20 29h4v1h-4z"/><path fill="#e2382d" d="M2 22h3v1h-3zM26 22h3v1h-3zM2 23h4v1h-4zM25 23h4v1h-4zM2 24h4v1h-4zM25 24h4v1h-4zM1 25h5v1h-5zM12 25h7v1h-7zM25 25h5v1h-5zM4 26h2v1h-2zM12 26h7v1h-7zM25 26h2v1h-2zM11 27h9v1h-9z"/><path fill="#b32324" d="M1 26h3v1h-3zM27 26h3v1h-3zM1 27h4v1h-4zM26 27h4v1h-4zM3 28h2v1h-2zM11 28h9v1h-9zM26 28h2v1h-2zM11 29h9v1h-9z"/></svg>
);

/** The detective duck. The look and movement are in the screen's stylesheet (.seek). */
export const DetectiveDuck = ({ onButton = false }: { onButton?: boolean }) => <span className={onButton ? "seek onbtn" : "seek"} role="img" aria-label="A pixel duck searching with a magnifying glass" />;
