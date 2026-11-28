import type { CSSProperties } from "react";


/**
 * The hero's one bold idea: a compass card drawn on the night sky, with β, α and γ Pyxidis (the stars whose
 * β→γ bearing the logo's needle follows) joined into its needle. On load the dial fades in, the needle draws itself
 * star to star, and the stars light up in turn. Decorative only. CC BY-SA 4.0.
 */

/** Four-point star (the shape of the earlier D1 mark's cut-outs). */
export function starPath(cx: number, cy: number, r: number) {
  const w = r * 0.26;
  return `M${cx} ${cy - r}L${cx + w} ${cy - w}L${cx + r} ${cy}L${cx + w} ${cy + w}L${cx} ${cy + r}L${cx - w} ${cy + w}L${cx - r} ${cy}L${cx - w} ${cy - w}Z`;
}

// A fixed, seeded star field so the server and every visit draw the same sky.
function field(count: number, w: number, h: number, seed: number) {
  let x = seed;
  const rnd = () => ((x = (x * 1664525 + 1013904223) % 4294967296) / 4294967296);
  return Array.from({ length: count }, () => ({ cx: rnd() * w, cy: rnd() * h, r: 0.5 + rnd() * 1.3, o: 0.12 + rnd() * 0.4 }));
}

const delay = (ms: number) => ({ "--d": `${ms}ms` }) as CSSProperties;

function Dial({ cx, cy, r, inner = true }: { cx: number; cy: number; r: number; inner?: boolean }) {
  const ticks = Array.from({ length: 120 }, (_, i) => {
    const a = (i * 3 * Math.PI) / 180;
    const major = i % 10 === 0;
    const r1 = r - (major ? 22 : 9);
    return (
      <line
        key={i}
        x1={cx + Math.sin(a) * r1}
        y1={cy - Math.cos(a) * r1}
        x2={cx + Math.sin(a) * r}
        y2={cy - Math.cos(a) * r}
        strokeWidth={major ? 1.6 : 1}
      />
    );
  });
  return (
    <g className="landing-fade" style={delay(0)}>
      <g stroke="var(--sea)" strokeOpacity={0.24} fill="none">
        <circle cx={cx} cy={cy} r={r} />
        <circle cx={cx} cy={cy} r={r * 0.78} strokeDasharray="2 7" />
        {inner && <circle cx={cx} cy={cy} r={r * 0.36} strokeOpacity={0.1} />}
        {ticks}
      </g>
      <text x={cx} y={cy - r - 14} textAnchor="middle" fill="var(--copper-light)" fillOpacity={0.75} fontSize={18} fontWeight={700}>
        N
      </text>
    </g>
  );
}

function Needle({ points, size, id }: { points: [number, number][]; size: number[]; id: string }) {
  const [b, a, g] = points;
  return (
    <g>
      <defs>
        <radialGradient id={id}>
          <stop offset="0" stopColor="var(--copper-light)" stopOpacity={0.45} />
          <stop offset="1" stopColor="var(--copper-light)" stopOpacity={0} />
        </radialGradient>
      </defs>
      <path
        d={`M${b[0]} ${b[1]}L${a[0]} ${a[1]}L${g[0]} ${g[1]}`}
        pathLength={1}
        className="landing-draw"
        style={delay(250)}
        fill="none"
        stroke="var(--sea)"
        strokeOpacity={0.8}
        strokeWidth={1.6}
      />
      {points.map(([x, y], i) => (
        <g key={i} className="landing-star" style={delay(300 + i * 450)}>
          <circle cx={x} cy={y} r={size[i] * 2.6} fill={`url(#${id})`} />
          <path d={starPath(x, y, size[i])} fill="var(--copper-light)" />
        </g>
      ))}
    </g>
  );
}

const WIDE = field(90, 1440, 860, 7);
const NARROW = field(30, 390, 180, 11);

/** Desktop: a large dial centred on α, the needle sweeping from bottom left to top right. */
export function ConstellationWide() {
  const a: [number, number] = [800, 400];
  return (
    <svg
      aria-hidden
      viewBox="0 0 1440 860"
      preserveAspectRatio="xMidYMid slice"
      className="pointer-events-none absolute inset-0 hidden size-full lg:block"
    >
      <g fill="#fff">
        {WIDE.map((p, i) => (
          <circle key={i} cx={p.cx} cy={p.cy} r={p.r} opacity={p.o} />
        ))}
      </g>
      <Dial cx={a[0]} cy={a[1]} r={420} />
      <Needle points={[[150, 770], a, [1360, 60]]} size={[13, 19, 12]} id="landing-glow-wide" />
    </svg>
  );
}

/** Phones and tablets: the needle in a band above the headline, on the top arc of a large dial. */
export function ConstellationNarrow() {
  const a: [number, number] = [210, 92];
  return (
    <svg
      aria-hidden
      viewBox="0 0 390 180"
      preserveAspectRatio="xMidYMid meet"
      className="pointer-events-none absolute inset-x-0 top-0 mx-auto h-[180px] w-full max-w-[640px] lg:hidden"
    >
      <g fill="#fff">
        {NARROW.map((p, i) => (
          <circle key={i} cx={p.cx} cy={p.cy} r={p.r} opacity={p.o} />
        ))}
      </g>
      <Dial cx={a[0]} cy={a[1]} r={260} inner={false} />
      <Needle points={[[40, 160], a, [360, 30]]} size={[8, 12, 7.5]} id="landing-glow-narrow" />
    </svg>
  );
}

/** The three stars on their own, as a small recurring mark (section openers, the closing call). */
export function NeedleMark({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 64 40" className={className}>
      <path d="M8 34L32 20L56 6" fill="none" stroke="currentColor" strokeOpacity={0.5} strokeWidth={1.2} />
      <path d={starPath(8, 34, 5)} fill="var(--copper-light)" />
      <path d={starPath(32, 20, 7)} fill="var(--copper-light)" />
      <path d={starPath(56, 6, 4.6)} fill="var(--copper-light)" />
    </svg>
  );
}
