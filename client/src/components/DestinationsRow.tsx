import { useState } from "react";

import { findByCrs } from "../stations";
import { StationPicker } from "./StationPicker";

interface Props {
  origin: string;
  destinations: string[];
  onAdd: (crs: string) => void;
  onRemove: (crs: string) => void;
}

export function DestinationsRow({
  origin,
  destinations,
  onAdd,
  onRemove,
}: Props) {
  const [adding, setAdding] = useState(false);

  const handleAdd = (crs: string) => {
    onAdd(crs);
    setAdding(false);
  };

  return (
    <div className="chips">
      {destinations.map((crs) => {
        const station = findByCrs(crs);
        const label = station ? `${station.name} (${crs})` : crs;
        return (
          <span key={crs} className="chip">
            <span className="chip-label">{label}</span>
            <button
              type="button"
              className="chip-remove"
              aria-label={`Remove ${label}`}
              onClick={() => onRemove(crs)}
            >
              ×
            </button>
          </span>
        );
      })}
      {adding ? (
        <span className="chip-picker">
          <StationPicker
            value=""
            onChange={handleAdd}
            placeholder="Type to search…"
            excludeCrs={[origin, ...destinations]}
            autoFocus
          />
          <button
            type="button"
            className="chip-cancel"
            onClick={() => setAdding(false)}
          >
            Cancel
          </button>
        </span>
      ) : (
        <button
          type="button"
          className="chip-add"
          onClick={() => setAdding(true)}
        >
          + Add destination
        </button>
      )}
    </div>
  );
}
