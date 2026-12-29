/** Flat drawings for the pricing game: ten scenes and a customer whose looks follow from their name. */
import type { ReactNode } from "react";

const I = "#1b2a2c", Y = "#ffd02e", R = "#d9502b", W = "#fdf8ea", B = "#2f6fb5", G = "#3f7d53", T = "#0f8f78";
const flags = (x: number, y: number, w: number, n: number) => <g><path d={`M${x} ${y}q${w / 2} 34 ${w} 0`} fill="none" stroke={I} strokeWidth={2} />{Array.from({ length: n }, (_, i) => { const t = (i + 0.5) / n, X = x + w * t, d = y + 68 * t * (1 - t); return <path key={i} d={`M${X - 9} ${d}h18l-9 20z`} fill={[R, Y, B, W][i % 4]} />; })}</g>;
const tree = (x: number, y: number, s = 1, c = G) => <g transform={`translate(${x} ${y}) scale(${s})`}><path d="M-5 0h10v-46h-10z" fill="#6b4a32" /><circle cy={-74} r={38} fill={c} /><circle cx={-24} cy={-54} r={25} fill={c} /><circle cx={25} cy={-54} r={25} fill={c} /></g>;
const stall = (x: number, c: string, goods: ReactNode) => <g transform={`translate(${x} 0)`}><path d="M8 250v130M142 250v130" stroke={I} strokeWidth={6} /><path d="M0 322h150v58H0z" fill="#a9713f" /><path d="M0 322h150v10H0z" fill="#c48a52" />{goods}{Array.from({ length: 6 }, (_, i) => <path key={i} d={`M${12 + i * 21} 205h21L${i * 25 + 25} 253a12.500 10 0 0 1 -25 0z`} fill={i % 2 ? W : c} />)}</g>;
const chair = (x: number, y: number) => <path key={x} d={`M${x} ${y - 44}v44M${x} ${y - 20}h22v20`} fill="none" stroke={W} strokeWidth={5} />;

type Scene = { sky: string; land: string; art: ReactNode };
const SCENES: Record<string, Scene> = {
  tent: { sky: "#f9dfae", land: "#cf9b52", art: <>
    <path d="M650 118v-46" stroke={I} strokeWidth={5} /><path d="M652 72l44 14l-44 14z" fill={R} />
    {[0, 1, 2, 3, 4, 5, 6].map((i) => <path key={i} d={`M650 116L${470 + i * 51.400} 250h51.400z`} fill={i % 2 ? W : R} />)}
    {[0, 1, 2, 3, 4, 5, 6].map((i) => <path key={i} d={`M${470 + i * 51.400} 250h51.400v130h-51.400z`} fill={i % 2 ? "#f3e7c9" : "#bd4020"} />)}
    {[0, 1, 2, 3, 4, 5, 6].map((i) => <path key={i} d={`M${470 + i * 51.400} 250h51.400a25.700 20 0 0 1 -51.400 0z`} fill={i % 2 ? R : Y} />)}
    <path d="M612 380q4-84 38-100q34 16 38 100z" fill={I} /><path d="M470 250L420 384M830 250L880 384" stroke={I} strokeWidth={3} /></> },
  stage: { sky: "#f6cdb8", land: "#7a4a5a", art: <>
    <path d="M490 150h330l24 26H466z" fill={I} /><path d="M480 176v176M830 176v176" stroke={I} strokeWidth={10} /><path d="M490 176h330v150H490z" fill="#5a2f49" />
    <path d="M560 176l-60 150h130zM750 176l-70 150h130z" fill={Y} opacity={0.4} /><path d="M655 176l-44 150h88z" fill={R} opacity={0.5} />
    {[540, 600, 655, 710, 770].map((x) => <path key={x} d={`M${x - 10} 176h20l5 17h-30z`} fill={W} />)}
    <path d="M655 326v-62" stroke={W} strokeWidth={4} /><circle cx={655} cy={260} r={7} fill={W} /><path d="M448 324h414v56H448z" fill="#3a2433" />
    {[452, 800].map((x) => <g key={x}><path d={`M${x} 232h58v92h-58z`} fill={I} /><circle cx={x + 29} cy={258} r={14} fill="#59686a" /><circle cx={x + 29} cy={296} r={20} fill="#59686a" /></g>)}</> },
  field: { sky: "#cfe5ea", land: "#4f9158", art: <>
    <path d="M470 380v-216M838 380v-216" stroke={I} strokeWidth={7} />{[470, 838].map((x) => <g key={x}><rect x={x - 38} y={126} width={76} height={42} rx={4} fill={I} />{[-24, 0, 24].map((d) => <circle key={d} cx={x + d} cy={147} r={8} fill={Y} />)}</g>)}
    <path d="M520 300h268v52H520z" fill="#b9c4bd" />{Array.from({ length: 36 }, (_, i) => <circle key={i} cx={534 + (i % 18) * 15} cy={i < 18 ? 312 : 332} r={5.500} fill={[R, Y, B, W, I][(i * 7) % 5]} />)}
    <path d="M592 362v-66h124v66" fill="none" stroke={W} strokeWidth={7} /><path d="M360 392h560M360 416h560" stroke={W} strokeWidth={4} opacity={0.75} /><circle cx={654} cy={396} r={12} fill={W} /></> },
  market: { sky: "#fbe6bd", land: "#c9ae86", art: <>{flags(430, 128, 230, 9)}{flags(660, 128, 230, 9)}
    {stall(428, R, <g>{[20, 44, 68, 92, 116].map((x) => <circle key={x} cx={x + 6} cy={312} r={13} fill="#e8892b" />)}</g>)}
    {stall(592, T, <g>{[16, 50, 84, 112].map((x, i) => <path key={x} d={`M${x} 322v-${26 + (i % 2) * 14}h22v${26 + (i % 2) * 14}z`} fill={[B, Y, R, W][i]} />)}</g>)}
    {stall(756, B, <g>{[24, 58, 92, 122].map((x) => <path key={x} d={`M${x - 14} 322q14-42 28 0z`} fill={G} />)}</g>)}</> },
  water: { sky: "#d5e9e6", land: "#2c7f97", art: <>
    <circle cx={800} cy={150} r={38} fill={Y} /><path d="M560 340V130l108 168H560z" fill={W} /><path d="M548 340V166l-74 132h74z" fill={R} /><path d="M462 318h224l-34 48H494z" fill={I} />
    <path d="M770 352v-30M826 352v-30M882 352v-30" stroke="#5d3f2a" strokeWidth={9} /><path d="M744 306h170v16H744z" fill="#a9713f" /><path d="M744 322h170" stroke="#7d5231" strokeWidth={4} />
    {[372, 400].map((y, j) => <path key={y} d={`M${360 + j * 20} ${y}${"q15 -12 30 0t30 0".repeat(10)}`} fill="none" stroke="#8fc6d1" strokeWidth={4} />)}</> },
  road: { sky: "#fad9c2", land: "#8aa05c", art: <>
    <path d="M380 362q90-120 200-60q120-130 330 20v60H380z" fill="#6f8a4c" /><path d="M560 420L640 312h34l120 108z" fill="#4a5557" /><path d="M656 318l2 14M660 344l4 20M668 378l7 34" stroke={W} strokeWidth={5} />
    <path d="M486 372V190M828 372V190" stroke={I} strokeWidth={8} /><path d="M478 176h358v52H478z" fill={R} /><path d="M478 176h52v52h-52zM784 176h52v52h-52z" fill={W} />{[0, 1, 2, 3].map((i) => <g key={i} fill={I}><path d={`M${478 + (i % 2) * 26} ${176 + (i > 1 ? 26 : 0) + 0}h13v13h-13zM${491 + (i % 2) * 26} ${189 + (i > 1 ? 26 : 0)}h13v13h-13z`} /><path d={`M${784 + (i % 2) * 26} ${176 + (i > 1 ? 26 : 0)}h13v13h-13zM${797 + (i % 2) * 26} ${189 + (i > 1 ? 26 : 0)}h13v13h-13z`} /></g>)}
    <path d="M556 202h202" stroke={W} strokeWidth={9} strokeDasharray="26 10" />{[524, 800].map((x) => <g key={x}><path d={`M${x - 16} 402l12-42h8l12 42z`} fill="#ee7a2b" /><path d={`M${x - 10} 386h20`} stroke={W} strokeWidth={6} /></g>)}</> },
  farm: { sky: "#f8e4b4", land: "#b98a3e", art: <>
    <path d="M790 380V196a34 30 0 0 1 68 0v184z" fill="#9fb0ae" /><path d="M790 230h68M790 270h68M790 310h68" stroke="#7d908e" strokeWidth={4} />
    <path d="M520 380V256l40-62h150l40 62v124z" fill="#b63a22" /><path d="M508 262l46-76h162l46 76" fill="none" stroke={I} strokeWidth={10} strokeLinejoin="round" /><path d="M592 380v-82h86v82z" fill="#7d2413" /><path d="M592 298l86 82M678 298l-86 82M592 298h86v82h-86z" fill="none" stroke={W} strokeWidth={5} /><path d="M616 218h38v32h-38z" fill={W} /><path d="M635 218v32M616 234h38" stroke="#b63a22" strokeWidth={4} />
    <path d="M370 352h140M370 374h140" stroke={W} strokeWidth={6} />{[384, 430, 476].map((x) => <path key={x} d={`M${x} 392v-54`} stroke={W} strokeWidth={8} />)}{[398, 414].map((y) => <path key={y} d={`M360 ${y}h560`} stroke="#97702f" strokeWidth={5} strokeDasharray="30 12" />)}</> },
  sky: { sky: "#cfe6f3", land: "#7da05a", art: <>
    <path d="M360 392q130-96 280-34q150-80 290 20v60H360z" fill="#5f8746" />
    {([[560, 150, 1, R, Y], [730, 205, 0.72, B, W], [842, 118, 0.52, T, Y]] as const).map(([x, y, s, a, b]) => <g key={x} transform={`translate(${x} ${y}) scale(${s})`}><path d="M0-86c58 0 88 40 88 82c0 44-44 70-62 104h-52c-18-34-62-60-62-104c0-42 30-82 88-82z" fill={a} /><path d="M0-86c30 0 40 40 40 82c0 44-18 70-24 104h-32c-6-34-24-60-24-104c0-42 10-82 40-82z" fill={b} /><path d="M-14-86h28c4 20 8 50 8 82c0 44-6 70-8 104h-28c-2-34-8-60-8-104c0-32 4-62 8-82z" fill={a} /><path d="M-24 100l8 30M24 100l-8 30" stroke={I} strokeWidth={3} /><path d="M-19 130h38l-4 28h-30z" fill="#8a5a34" /></g>)}</> },
  garden: { sky: "#f7d9cf", land: "#6d9a5b", art: <>
    {tree(452, 380, 1.150)}{tree(872, 384, 1.300, "#35704a")}
    <path d="M580 384V240a78 78 0 0 1 156 0v144" fill="none" stroke={W} strokeWidth={12} />{Array.from({ length: 13 }, (_, i) => { const a = Math.PI * (1 + i / 12); return <circle key={i} cx={658 + 78 * Math.cos(a)} cy={240 + 78 * Math.sin(a)} r={i % 2 ? 11 : 15} fill={[R, "#f2a0a8", Y][i % 3]} />; })}
    <path d="M630 420l14-46h28l14 46z" fill={W} opacity={0.85} />{[520, 552, 750, 782].map((x) => chair(x, 402))}{flags(470, 92, 380, 14)}</> },
  film: { sky: "#e4dcc9", land: "#57605f", art: <>
    <path d="M600 262l-52 128M618 262v130M636 262l52 128" stroke={I} strokeWidth={8} /><rect x={554} y={186} width={128} height={78} rx={8} fill={I} /><path d="M554 206l-46-18v72l46-18z" fill="#3c4b4d" /><circle cx={588} cy={158} r={31} fill="#3c4b4d" /><circle cx={650} cy={158} r={31} fill="#3c4b4d" /><circle cx={588} cy={158} r={9} fill={Y} /><circle cx={650} cy={158} r={9} fill={Y} /><circle cx={662} cy={208} r={6} fill={R} />
    <path d="M746 300h104M752 300l84 88M842 300l-84 88" stroke="#a9713f" strokeWidth={8} /><path d="M742 292h112v14H742z" fill={R} /><path d="M748 226h100v34H748z" fill={R} /><path d="M750 300v-76M846 300v-76" stroke="#a9713f" strokeWidth={7} />
    <path d="M430 384v-210" stroke={I} strokeWidth={6} /><path d="M394 128h72l12 50h-96z" fill={I} /><path d="M386 178h88l60 120H350z" fill={Y} opacity={0.35} /></> },
};

/** `rain` from 0 to 1: how hard it falls. */
export function Scene({ name, rain = 0, children }: { name: string; rain?: number; children?: ReactNode }) {
  const s = SCENES[name] ?? SCENES.field;
  return (
    <svg className="art" viewBox="0 0 920 430" preserveAspectRatio="xMaxYMax slice" aria-hidden="true">
      <rect width={920} height={430} fill={s.sky} /><path d="M0 372h920v58H0z" fill={s.land} />{s.art}
      <rect className="gloom" width={920} height={430} fill="#17353f" style={{ opacity: rain ? 0.22 + 0.2 * rain : 0 }} />
      <g className="rain" style={{ opacity: rain ? 1 : 0 }}>{Array.from({ length: 74 }, (_, i) => <path key={i} d={`M${(i * 137) % 960} ${-40 - ((i * 71) % 430)}l-7 34`} stroke="#eaf6fa" strokeWidth={3} strokeLinecap="round" opacity={i / 74 < 0.35 + rain * 0.65 ? 0.85 : 0} />)}</g>
      {children}
    </svg>
  );
}

const FEMALE_NAMES = new Set("Marisol Odette Priya Lupe Gwen Amara Ingrid Beatrix Salma Mei Dolores Clementine Harriet Rosalind Paloma Edith Freya Anika Thandiwe Simone Winifred Constance Pearl Flora Leila Ximena Alma Ines Roxanne Zainab Mabel Tess".split(" "));
const MALE_NAMES = new Set("Dev Hank Tobias Rafael Otis Kofi Walter Jasper Bruno Emeka Cyrus Mateo Leroy Gus Ralph Ezra Omar Dmitri Quentin Barnaby Desmond Virgil Arlo Cornelius Ruben".split(" "));
const FEMALE_ROLES = new Set(["Bride", "Grandmother to be", "Queen of the realm", "Duchess of the tea society", "Soprano"]);
const MALE_ROLES = new Set(["Groom", "Proud father", "Knight"]);
const FEMALE_STYLES = [1, 2, 6, 7], MALE_STYLES = [0, 3, 4, 5], ANY_STYLES = [0, 1, 2, 3, 5, 6, 7];
const SKIN = ["#f6d3b8", "#eab891", "#d39a6a", "#b07645", "#855230", "#5d3822"], HAIR = ["#1d1a1a", "#3b2417", "#6b3b1c", "#a5542a", "#d6a24c", "#b9b6ae", "#d8d2c4"], CLOTH = ["#2f6fb5", "#d9502b", "#0f8f78", "#7a4a8c", "#e2a81b", "#33484b", "#b83f63", "#5d7f3a"];
export const hash = (s: string) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h ^= h >>> 13; h = Math.imul(h, 1540483477); return (h ^ (h >>> 15)) >>> 0; };
export type Mood = "ask" | "no" | "yes" | "gone";
/** A customer from the chest up, in a box of 240 by 300. */
export function Person({ name, who = "", scene, mood = "ask" }: { name: string; who?: string; scene: string; mood?: Mood }) {
  const h = hash(name), pick = (n: number, k: number) => Math.floor(h / k) % n;
  const first = name.split(" ")[0];
  const presentation = FEMALE_ROLES.has(who) ? "f" : MALE_ROLES.has(who) ? "m" : FEMALE_NAMES.has(first) ? "f" : MALE_NAMES.has(first) ? "m" : "n";
  const styles = presentation === "f" ? FEMALE_STYLES : presentation === "m" ? MALE_STYLES : ANY_STYLES;
  const skin = SKIN[pick(6, 1)], hair = HAIR[pick(7, 7)], cloth = CLOTH[pick(8, 53)], style = styles[pick(styles.length, 419)], glasses = pick(4, 3331) === 0, beard = presentation === "m" && pick(5, 13441) === 0 && [0, 3, 4, 5].includes(style), collar = presentation === "f" ? pick(2, 71119) : pick(3, 71119), wide = 58 + pick(3, 97) * 4;
  const hat = pick(3, 1709) ? "" : ({ farm: "straw", water: "cap", film: "beret", field: "ball", road: "ball", market: "chef" } as Record<string, string>)[scene] ?? "";
  const face = "#0000002e", line = skin === SKIN[5] || skin === SKIN[4] ? "#1a0f0a" : "#3a2018";
  return (
    <g className={`person ${mood}`}>
      {style === 1 && <path d={`M${120 - wide - 14} 120q0-84 ${wide + 14}-84t${wide + 14} 84v118H${120 - wide - 14}z`} fill={hair} />}
      {style === 2 && hat !== "chef" && <circle cx={120} cy={32} r={27} fill={hair} />}{style === 6 && <path d="M176 84q52 10 38 96q-10 28-24 6q8-54-22-66z" fill={hair} />}
      {style === 3 && <circle cx={120} cy={92} r={wide + 32} fill={hair} />}{style === 7 && <path d={`M${120 - wide - 12} 186V110q0-70 ${wide + 12}-70t${wide + 12} 70v76z`} fill={hair} />}
      <path d="M6 300q0-76 72-88h84q72 12 72 88z" fill={cloth} /><path d="M97 176h46v40q-23 24-46 0z" fill={skin} /><path d="M97 190q23 22 46 0v12q-23 20-46 0z" fill={face} />
      {collar === 0 && <path d="M92 210l28 38l28-38l14 8l-42 60l-42-60z" fill={W} />}{collar === 1 && <path d="M88 212q32 34 64 0v14q-32 30-64 0z" fill="#0000003d" />}{collar === 2 && <><path d="M92 210l28 30l28-30l10 90H82z" fill={W} /><path d="M113 238h14l6 62h-26z" fill={[R, I, B, Y, T][pick(5, 211)]} /></>}
      <circle cx={120 - wide} cy={126} r={12} fill={skin} /><circle cx={120 + wide} cy={126} r={12} fill={skin} /><rect x={120 - wide} y={52} width={2 * wide} height={142} rx={wide - 2} fill={skin} />
      {beard && <path d={`M${120 - wide} 128q6 12 ${wide - 22} 14q22-8 44 0q${wide - 28}-2 ${wide - 22}-14v14q0 62-${wide} 62t-${wide}-62z`} fill={hair} />}
      {style === 0 && <path d={`M${120 - wide - 2} 112q-6-66 ${wide - 4}-68q${wide + 14}-6 ${wide + 8} 68q-10-30-28-34q-46 10-76-4q-14 14-20 38z`} fill={hair} />}
      {(style === 1 || style === 2 || style === 6) && <path d={`M${120 - wide - 4} 118q-2-74 ${wide + 4}-74t${wide + 4} 74q-6-40-44-54q-24 26-66 26q-8 10-10 28z`} fill={hair} />}
      {style === 3 && <path d={`M${120 - wide - 2} 106V50h${2 * wide + 4}v56q-16-24-${wide + 2}-24t-${wide + 2} 24z`} fill={hair} />}
      {style === 4 && <path d={`M${120 - wide - 3} 132q-8-30 2-44q10 8 8 44zM${120 + wide + 3} 132q8-30-2-44q-10 8-8 44z`} fill={hair} />}
      {style === 5 && <g fill={hair}>{[0, 1, 2, 3, 4, 5].map((i) => <circle key={i} cx={120 - wide + 6 + i * ((2 * wide - 12) / 5)} cy={i % 5 ? 58 - (i % 2) * 8 : 76} r={21} />)}</g>}
      {style === 7 && <path d={`M${120 - wide - 4} 122V96q4-52 ${wide + 4}-52t${wide + 4} 52v26q-6-22-10-34H${120 - wide + 6}q-6 14-10 34z`} fill={hair} />}
      {hat === "straw" && <><ellipse cx={120} cy={72} rx={104} ry={17} fill="#d9a94a" /><path d="M72 70q4-54 48-54t48 54z" fill="#e9c069" /><path d="M71 62q49 14 98 0v12q-49 12-98 0z" fill={R} /></>}
      {hat === "cap" && <><path d="M58 60q0-38 62-38t62 38l-8 18H66z" fill={W} /><path d="M62 66h116v16H62z" fill={I} /><path d="M66 82h108q-10 16-54 16t-54-16z" fill={I} /><circle cx={120} cy={50} r={9} fill={Y} /></>}
      {hat === "beret" && <><ellipse cx={128} cy={54} rx={76} ry={25} fill={I} /><path d="M128 32l5-14" stroke={I} strokeWidth={6} /></>}
      {hat === "ball" && <><path d="M58 82q0-56 62-56t62 56z" fill={cloth === R ? B : R} /><path d="M96 82h104q10 14-10 14H96z" fill={I} /></>}
      {hat === "chef" && <><path d="M70 74V54q-26-8-14-28q14-16 34-6q28-24 60 0q26-8 34 10q6 18-14 24v20z" fill={W} /><path d="M70 66h100v12H70z" fill="#e3dcc8" /></>}
      <g className="eyes" fill={line}>{mood === "yes" ? <path d="M84 124q10-12 20 0M136 124q10-12 20 0" fill="none" stroke={line} strokeWidth={5} strokeLinecap="round" /> : <><circle cx={94} cy={122} r={6} /><circle cx={146} cy={122} r={6} /></>}</g>
      <path d={mood === "no" || mood === "gone" ? "M80 100l26 8M160 100l-26 8" : "M80 104q12-8 25-2M160 104q-12-8-25-2"} fill="none" stroke={line} strokeWidth={5} strokeLinecap="round" />
      {glasses && <g fill="#ffffff2e" stroke={I} strokeWidth={4}><circle cx={94} cy={122} r={18} /><circle cx={146} cy={122} r={18} /><path d="M112 120q8-6 16 0" fill="none" /></g>}
      <path d="M118 128q-9 18 6 18" fill="none" stroke="#00000059" strokeWidth={4} strokeLinecap="round" />
      {mood === "yes" ? <path d="M98 158h44q-4 22-22 22t-22-22z" fill={W} stroke={line} strokeWidth={4} strokeLinejoin="round" /> : <path d={{ ask: "M104 164q16 9 32 0", no: "M102 170q18-14 36 0", gone: "M104 166h32" }[mood]} fill="none" stroke={line} strokeWidth={5} strokeLinecap="round" />}
    </g>
  );
}
