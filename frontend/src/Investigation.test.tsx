// @vitest-environment jsdom
import { test, expect, vi } from "vitest";
import { render, fireEvent } from "@testing-library/react";
import { ReportView, NewRun } from "./Investigation";
import { MemoryRouter } from "react-router-dom";
test("abstention exposes observations and exact evidence IDs", () => {
  const open = vi.fn();
  const screen = render(
    <ReportView
      open={open}
      report={{
        summary: "Timeout",
        affected_services: ["orders"],
        confidence: "low",
        observations: [{ description: "Slow", evidence_ids: ["LOG-4"] }],
        probable_root_cause: null,
        alternative_hypotheses: [],
        recommendations: [],
        verification_steps: [],
        missing_information: ["Traffic"],
        limitations: ["Missing metrics"],
      }}
    />,
  );
  expect(screen.getByText(/Insufficient evidence/)).toBeTruthy();
  fireEvent.click(screen.getByText("LOG-4"));
  expect(open).toHaveBeenCalledWith("LOG-4");
});
test("incident form requires title and description", () => {
  const screen = render(
    <MemoryRouter>
      <NewRun
        projects={[
          {
            id: 1,
            name: "Billing",
            language: "Go",
            repository: null,
            environment: "prod",
            archived: false,
          },
        ]}
      />
    </MemoryRouter>,
  );
  expect(
    (
      screen.getByLabelText("Incident title") as HTMLInputElement
    ).checkValidity(),
  ).toBe(false);
  expect(
    (screen.getByLabelText("Description") as HTMLTextAreaElement).required,
  ).toBe(true);
});
