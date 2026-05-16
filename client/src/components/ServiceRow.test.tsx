import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Service } from "../types";
import { ServiceRow } from "./ServiceRow";

const base: Service = {
  service_id: "W1",
  scheduled: "09:14",
  expected: "09:14",
  delay_minutes: 0,
  destination_name: "Cambridge",
  destination_crs: "CBG",
  platform: "3",
  is_cancelled: false,
  cancel_reason: null,
  journey_minutes: 38,
  calling_points_count: 6,
};

describe("ServiceRow", () => {
  it("shows scheduled time and 'On time' status when not delayed", () => {
    render(<ServiceRow service={base} />);

    expect(screen.getByText("09:14")).toBeInTheDocument();
    expect(screen.getByText(/on time/i)).toBeInTheDocument();
  });

  it("shows '+N min' delay when delayed", () => {
    render(<ServiceRow service={{ ...base, expected: "09:17", delay_minutes: 3 }} />);

    expect(screen.getByText("+3 min")).toBeInTheDocument();
  });

  it("shows journey time and stop count", () => {
    render(<ServiceRow service={base} />);

    expect(screen.getByText(/38 min/)).toBeInTheDocument();
    expect(screen.getByText(/6 stops/)).toBeInTheDocument();
  });

  it("renders platform when present", () => {
    render(<ServiceRow service={base} />);

    expect(screen.getByText(/plat 3/i)).toBeInTheDocument();
  });

  it("shows 'Cancelled' and cancel reason when cancelled", () => {
    render(
      <ServiceRow
        service={{
          ...base,
          is_cancelled: true,
          cancel_reason: "Signalling failure",
        }}
      />,
    );

    expect(screen.getByText(/cancelled/i)).toBeInTheDocument();
    expect(screen.getByText(/signalling failure/i)).toBeInTheDocument();
  });
});
