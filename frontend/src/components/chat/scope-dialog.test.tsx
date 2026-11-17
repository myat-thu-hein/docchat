import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ScopeDialog } from "./scope-dialog";

vi.mock("@/hooks/use-documents", () => ({
  useDocuments: () => ({
    data: [
      { id: "d1", filename: "HW_1.pdf", status: "ready" },
      { id: "d2", filename: "HW_3.pdf", status: "ready" },
      { id: "d3", filename: "draft.pdf", status: "parsing" },
    ],
  }),
}));

function renderDialog(initial: string[] | null, onConfirm = vi.fn()) {
  render(
    <ScopeDialog
      open
      onOpenChange={vi.fn()}
      collectionId="c1"
      initial={initial}
      confirmLabel="Save"
      onConfirm={onConfirm}
    />,
  );
  return onConfirm;
}

describe("<ScopeDialog />", () => {
  it("opens with every ready document ticked when the chat searches everything", () => {
    renderDialog(null);

    expect(
      screen.getByRole("checkbox", { name: "All documents in this collection" }),
    ).toBeChecked();
    expect(screen.getByRole("checkbox", { name: "HW_1.pdf" })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: "HW_3.pdf" })).toBeChecked();
    expect(screen.queryByText("draft.pdf")).not.toBeInTheDocument(); // not ready yet
  });

  it("opens with the chat's current selection and saves a subset", async () => {
    const onConfirm = renderDialog(["d2"]);

    expect(screen.getByRole("checkbox", { name: "HW_1.pdf" })).not.toBeChecked();
    expect(screen.getByRole("checkbox", { name: "HW_3.pdf" })).toBeChecked();
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(onConfirm).toHaveBeenCalledWith(["d2"]);
  });

  it("saves null (whole collection) when everything is ticked", async () => {
    const onConfirm = renderDialog(["d2"]);

    await userEvent.click(screen.getByRole("checkbox", { name: "HW_1.pdf" }));
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(onConfirm).toHaveBeenCalledWith(null);
  });
});
