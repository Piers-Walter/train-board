import { useEffect, useMemo, useRef, useState } from "react";

import { findByCrs, STATIONS, Station } from "../stations";

interface Props {
  value: string;
  onChange: (crs: string) => void;
  placeholder?: string;
  excludeCrs?: string[];
  autoFocus?: boolean;
}

export function StationPicker({
  value,
  onChange,
  placeholder,
  excludeCrs = [],
  autoFocus = false,
}: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [highlight, setHighlight] = useState(0);
  const containerRef = useRef<HTMLDivElement>(null);

  const display = useMemo(() => {
    const station = findByCrs(value);
    return station ? `${station.name} (${station.crs})` : value;
  }, [value]);

  const excludeSet = useMemo(
    () => new Set(excludeCrs.map((c) => c.toUpperCase())),
    [excludeCrs],
  );

  const results: Station[] = useMemo(() => {
    if (!open) return [];
    const q = query.trim();
    if (q === "") return [];
    const ql = q.toLowerCase();

    const namePrefix: Station[] = [];
    const nameMatch: Station[] = [];
    const crsMatch: Station[] = [];

    for (const s of STATIONS) {
      if (excludeSet.has(s.crs)) continue;
      const nameLower = s.name.toLowerCase();
      const crsLower = s.crs.toLowerCase();
      if (crsLower === ql || crsLower.startsWith(ql)) {
        // CRS match: put in crsMatch so name matches rank higher
        crsMatch.push(s);
      } else if (nameLower.startsWith(ql)) {
        namePrefix.push(s);
      } else if (nameLower.includes(ql)) {
        nameMatch.push(s);
      }
    }

    return [...namePrefix, ...nameMatch, ...crsMatch].slice(0, 20);
  }, [open, query, excludeSet]);

  useEffect(() => {
    setHighlight(0);
  }, [query]);

  useEffect(() => {
    if (!open) return;
    const onDocClick = (e: MouseEvent) => {
      if (!containerRef.current?.contains(e.target as Node)) {
        setOpen(false);
        setQuery("");
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [open]);

  const pick = (station: Station) => {
    onChange(station.crs);
    setOpen(false);
    setQuery("");
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlight((h) => Math.min(h + 1, results.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlight((h) => Math.max(h - 1, 0));
    } else if (e.key === "Enter" && results[highlight]) {
      e.preventDefault();
      pick(results[highlight]);
    } else if (e.key === "Escape") {
      setOpen(false);
      setQuery("");
    }
  };

  return (
    <div className="station-picker" ref={containerRef}>
      <input
        role="combobox"
        aria-expanded={open && results.length > 0}
        aria-autocomplete="list"
        autoFocus={autoFocus}
        value={open ? query : display}
        placeholder={placeholder}
        onFocus={() => {
          setOpen(true);
          setQuery("");
        }}
        onChange={(e) => {
          setOpen(true);
          setQuery(e.target.value);
        }}
        onKeyDown={onKeyDown}
      />
      {open && results.length > 0 && (
        <ul className="results" role="listbox">
          {results.map((s, i) => (
            <li
              key={s.crs}
              role="option"
              aria-selected={i === highlight}
              className={`result ${i === highlight ? "selected" : ""}`}
              onMouseDown={(e) => {
                e.preventDefault();
                pick(s);
              }}
              onClick={() => pick(s)}
            >
              {s.name} ({s.crs})
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
