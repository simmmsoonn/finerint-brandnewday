/** The narrowing funnel behind the six steps. "fill" goes from 0 to 600, 100 for each step. */
const LAYERS = [
  { path: "M0 0.0C45 0.0 50 17.5 100 17.5V82.5C50 82.5 45 100.0 0 100.0ZM100 17.5C145 17.5 150 30.0 200 30.0V70.0C150 70.0 145 82.5 100 82.5ZM200 30.0C245 30.0 250 36.9 300 36.9V63.1C250 63.1 245 70.0 200 70.0ZM300 36.9C345 36.9 350 40.6 400 40.6V59.4C350 59.4 345 63.1 300 63.1ZM400 40.6C445 40.6 450 43.1 500 43.1V56.9C450 56.9 445 59.4 400 59.4ZM500 43.1C545 43.1 550 44.4 600 44.4V55.6C550 55.6 545 56.9 500 56.9Z", empty: "#e3e1d3", full: "#fbdcc4" },
  { path: "M0 5.2C45 5.2 50 20.9 100 20.9V79.1C50 79.1 45 94.8 0 94.8ZM100 20.9C145 20.9 150 32.1 200 32.1V67.9C150 67.9 145 79.1 100 79.1ZM200 32.1C245 32.1 250 38.2 300 38.2V61.8C250 61.8 245 67.9 200 67.9ZM300 38.2C345 38.2 350 41.6 400 41.6V58.4C350 58.4 345 61.8 300 61.8ZM400 41.6C445 41.6 450 43.8 500 43.8V56.2C450 56.2 445 58.4 400 58.4ZM500 43.8C545 43.8 550 45.0 600 45.0V55.0C550 55.0 545 56.2 500 56.2Z", empty: "#d9d6c6", full: "#f3aa7d" },
  { path: "M0 10.0C45 10.0 50 24.0 100 24.0V76.0C50 76.0 45 90.0 0 90.0ZM100 24.0C145 24.0 150 34.0 200 34.0V66.0C150 66.0 145 76.0 100 76.0ZM200 34.0C245 34.0 250 39.5 300 39.5V60.5C250 60.5 245 66.0 200 66.0ZM300 39.5C345 39.5 350 42.5 400 42.5V57.5C350 57.5 345 60.5 300 60.5ZM400 42.5C445 42.5 450 44.5 500 44.5V55.5C450 55.5 445 57.5 400 57.5ZM500 44.5C545 44.5 550 45.5 600 45.5V54.5C550 54.5 545 55.5 500 55.5Z", empty: "#ccc9b7", full: "#d9541e" },
];

export const Flow = ({ fill }: { fill: number }) => (
  <svg className="flow" viewBox="0 0 600 100" preserveAspectRatio="none" aria-hidden>
    <defs>
      <clipPath id="filled">
        <rect className="fillto" x="0" y="0" height="100" style={{ width: `${fill}px` }} />
      </clipPath>
    </defs>
    {LAYERS.map((layer) => (
      <path key={layer.empty} d={layer.path} fill={layer.empty} />
    ))}
    <g clipPath="url(#filled)">
      {LAYERS.map((layer) => (
        <path key={layer.full} d={layer.path} fill={layer.full} />
      ))}
    </g>
    {[1, 2, 3, 4, 5].map((step) => (
      <rect key={step} x={step * 100 - 0.4} y="0" width="0.8" height="100" fill="#ebeae0" />
    ))}
  </svg>
);
