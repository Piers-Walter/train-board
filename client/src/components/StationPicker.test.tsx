import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { StationPicker } from "./StationPicker";

describe("StationPicker", () => {
  it("shows the current station's name", () => {
    render(
      <StationPicker value="LET" onChange={() => {}} />,
    );

    expect(screen.getByDisplayValue(/Letchworth/)).toBeInTheDocument();
  });

  it("shows the CRS code if value is unknown", () => {
    render(
      <StationPicker value="ZZZ" onChange={() => {}} />,
    );

    expect(screen.getByDisplayValue("ZZZ")).toBeInTheDocument();
  });

  it("typing filters the dropdown", () => {
    render(<StationPicker value="LET" onChange={() => {}} />);

    const input = screen.getByRole("combobox");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "cam" } });

    expect(screen.getByText("Cambridge (CBG)")).toBeInTheDocument();
  });

  it("Enter on a result calls onChange with the CRS", () => {
    const onChange = vi.fn();
    render(<StationPicker value="LET" onChange={onChange} />);

    const input = screen.getByRole("combobox");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "cam" } });
    fireEvent.keyDown(input, { key: "Enter" });

    expect(onChange).toHaveBeenCalledWith("CBG");
  });

  it("clicking a result calls onChange with the CRS", () => {
    const onChange = vi.fn();
    render(<StationPicker value="LET" onChange={onChange} />);

    const input = screen.getByRole("combobox");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "kings cross" } });

    fireEvent.click(screen.getByText("London Kings Cross (KGX)"));

    expect(onChange).toHaveBeenCalledWith("KGX");
  });

  it("excludeCrs hides those stations from results", () => {
    render(
      <StationPicker value="LET" onChange={() => {}} excludeCrs={["CBG"]} />,
    );

    const input = screen.getByRole("combobox");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "cam" } });

    expect(screen.queryByText("Cambridge (CBG)")).not.toBeInTheDocument();
  });
});
