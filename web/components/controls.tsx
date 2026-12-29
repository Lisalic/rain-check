"use client";
import { useEffect, useId, useRef, useState } from "react";
import { day } from "@/components/lib";

const Arrow = () => <svg width="12" height="8" viewBox="0 0 12 8" aria-hidden="true"><path d="m1 1 5 5 5-5" fill="none" stroke="currentColor" strokeWidth="2" /></svg>;

/** A list to pick one from. Arrow keys, Home, End, Enter, Escape and typing the first letters all work. */
export function Select({ name, value, options, onChange }: { name: string; value: string; options: [string, string][]; onChange: (v: string) => void }) {
  const id = useId(), [open, setOpen] = useState(false), [at, setAt] = useState(0), list = useRef<HTMLUListElement>(null), typed = useRef({ text: "", when: 0 });
  const now = Math.max(options.findIndex((o) => o[0] === value), 0);
  useEffect(() => { if (open) list.current?.children[at]?.scrollIntoView({ block: "nearest" }); }, [open, at]);
  const show = () => { setAt(now); setOpen(true); }, take = (i: number) => { setOpen(false); if (options[i][0] !== value) onChange(options[i][0]); };
  const key = (e: React.KeyboardEvent) => {
    const k = e.key, last = options.length - 1;
    if (k === "Tab") { if (open) take(at); return; }
    if (k === "Escape") return setOpen(false);
    if (k.length === 1 && k !== " " && !e.metaKey && !e.ctrlKey) {
      const t = typed.current; t.text = Date.now() - t.when > 700 ? k : t.text + k; t.when = Date.now();
      const i = options.findIndex((o) => o[1].toLowerCase().startsWith(t.text.toLowerCase())); if (!open) setOpen(true); if (i >= 0) setAt(i); return;
    }
    if (!["ArrowDown", "ArrowUp", "Home", "End", "Enter", " "].includes(k)) return;
    e.preventDefault();
    if (!open) return show();
    if (k === "Enter" || k === " ") return take(at);
    setAt(k === "Home" ? 0 : k === "End" ? last : Math.min(Math.max(at + (k === "ArrowDown" ? 1 : -1), 0), last));
  };
  return (
    <div className="field"><span className="name" id={`${id}n`}>{name}</span>
      <div className="pick">
        <button type="button" className="box" role="combobox" aria-haspopup="listbox" aria-expanded={open} aria-controls={`${id}l`} aria-labelledby={`${id}n ${id}v`} aria-activedescendant={open ? `${id}-${at}` : undefined} onClick={() => (open ? setOpen(false) : show())} onKeyDown={key} onBlur={() => setOpen(false)}><span id={`${id}v`}>{options[now][1]}</span><Arrow /></button>
        {open && <ul className="pop list" id={`${id}l`} role="listbox" aria-labelledby={`${id}n`} ref={list} onMouseDown={(e) => e.preventDefault()}>{options.map((o, i) => <li key={o[0]} id={`${id}-${i}`} role="option" aria-selected={i === now} className={i === at ? "at" : ""} onMouseEnter={() => setAt(i)} onClick={() => take(i)}>{o[1]}{i === now && <span aria-hidden="true">✓</span>}</li>)}</ul>}
      </div>
    </div>
  );
}

const shift = (iso: string, days: number) => new Date(Date.parse(`${iso}T12:00:00Z`) + days * 864e5).toISOString().slice(0, 10);
const months = (iso: string, n: number) => { const [y, m, d] = iso.split("-").map(Number), last = new Date(Date.UTC(y, m - 1 + n + 1, 0)).getUTCDate(); return new Date(Date.UTC(y, m - 1 + n, Math.min(d, last), 12)).toISOString().slice(0, 10); };
/** A calendar. Arrow keys move by day and week, Page Up and Page Down by month. */
export function DatePicker({ name, value, min, max, note, onChange }: { name: string; value: string; min: string; max: string; note: string; onChange: (v: string) => void }) {
  const id = useId(), [open, setOpen] = useState(false), [at, setAt] = useState(value), box = useRef<HTMLDivElement>(null), button = useRef<HTMLButtonElement>(null), grid = useRef<HTMLDivElement>(null), focus = useRef(false);
  const clamp = (v: string) => (v < min ? min : v > max ? max : v), close = () => { setOpen(false); button.current?.focus(); };
  useEffect(() => { if (open && focus.current) { focus.current = false; grid.current?.querySelector<HTMLButtonElement>("[tabindex='0']")?.focus(); } }, [open, at]);
  useEffect(() => { if (!open) return; const out = (e: PointerEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; document.addEventListener("pointerdown", out); return () => document.removeEventListener("pointerdown", out); }, [open]);
  const first = `${at.slice(0, 8)}01`, blank = new Date(`${first}T12:00:00Z`).getUTCDay(), days = Array.from({ length: new Date(Date.UTC(+at.slice(0, 4), +at.slice(5, 7), 0)).getUTCDate() }, (_, i) => shift(first, i));
  const key = (e: React.KeyboardEvent) => {
    const to: Record<string, string> = { ArrowLeft: shift(at, -1), ArrowRight: shift(at, 1), ArrowUp: shift(at, -7), ArrowDown: shift(at, 7), PageUp: months(at, -1), PageDown: months(at, 1), Home: first, End: days[days.length - 1] };
    if (to[e.key]) { e.preventDefault(); focus.current = true; setAt(clamp(to[e.key])); }
  };
  return (
    <div className="field"><span className="name" id={`${id}n`}>{name}</span>
      <div className="pick" ref={box} onKeyDown={(e) => { if (e.key === "Escape" && open) close(); }} onBlur={(e) => { if (open && e.relatedTarget && !box.current?.contains(e.relatedTarget)) setOpen(false); }}>
        <button type="button" ref={button} className="box" aria-haspopup="dialog" aria-expanded={open} aria-labelledby={`${id}n ${id}v`} onClick={() => { focus.current = true; setAt(clamp(value)); setOpen(!open); }}><span id={`${id}v`}><span className="wk">{day(value, { weekday: "short" })}, </span>{day(value, { month: "short", day: "numeric", year: "numeric" })}</span><Arrow /></button>
        {open && <div className="pop cal" role="dialog" aria-label={name}>
          <header><button type="button" aria-label="Earlier month" disabled={first <= min} onClick={() => setAt(clamp(months(at, -1)))}>‹</button><span aria-live="polite">{day(at, { month: "long", year: "numeric" })}</span><button type="button" aria-label="Later month" disabled={days[days.length - 1] >= max} onClick={() => setAt(clamp(months(at, 1)))}>›</button></header>
          <div className="days" ref={grid} onKeyDown={key}>{["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"].map((d) => <span key={d} aria-hidden="true">{d}</span>)}
            {days.map((d, i) => { const off = d < min || d > max; return <button type="button" key={d} style={i ? undefined : { gridColumnStart: blank + 1 }} tabIndex={d === at ? 0 : -1} aria-label={day(d)} aria-pressed={d === value} aria-disabled={off} onClick={() => { if (!off) { onChange(d); close(); } }}>{i + 1}</button>; })}</div>
          <p>{note}</p>
        </div>}
      </div>
    </div>
  );
}

export function Segments({ name, value, options, onChange }: { name: string; value: string; options: [string, string, string?][]; onChange: (v: string) => void }) {
  const id = useId();
  return <div className="field" role="radiogroup" aria-labelledby={id}><span className="name" id={id}>{name}</span><div className="seg">{options.map(([v, text, small]) => <label key={v}><input type="radio" name={id} value={v} checked={v === value} onChange={() => onChange(v)} />{text}{small && <small>{small}</small>}</label>)}</div></div>;
}
