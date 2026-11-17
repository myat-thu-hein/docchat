import { render as rtlRender, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";
import type { Citation } from "@/lib/types";

import { MessageBubble } from "./message-bubble";

const render = (ui: React.ReactElement) => rtlRender(<TooltipProvider>{ui}</TooltipProvider>);

const citation: Citation = {
  index: 1,
  chunk_id: "c1",
  document_id: "d1",
  filename: "handbook.pdf",
  page_number: 3,
  content: "The stipend is EUR 750.",
};

describe("<MessageBubble />", () => {
  it("renders citation markers as buttons that open the source", async () => {
    const onCite = vi.fn();
    render(
      <MessageBubble
        message={{
          role: "assistant",
          content: "The stipend is **EUR 750** [1].",
          citations: [citation],
        }}
        onCite={onCite}
      />,
    );

    expect(screen.getByText("EUR 750").tagName).toBe("STRONG");
    await userEvent.click(screen.getByRole("button", { name: "Source 1: handbook.pdf, page 3" }));
    expect(onCite).toHaveBeenCalledWith(citation);
    // The source list under the answer opens the same citation.
    await userEvent.click(
      screen.getByRole("button", { name: "Open source 1: handbook.pdf, page 3" }),
    );
    expect(onCite).toHaveBeenCalledTimes(2);
  });

  it("disables markers that point to a missing source", () => {
    render(
      <MessageBubble
        message={{ role: "assistant", content: "Claim [7].", citations: [] }}
        onCite={vi.fn()}
      />,
    );
    expect(screen.getByRole("button", { name: "7" })).toBeDisabled();
  });

  it("shows what it's doing while waiting for the first words", () => {
    render(
      <MessageBubble
        streaming
        status="Searching all 2 documents…"
        message={{ role: "assistant", content: "", citations: [] }}
        onCite={vi.fn()}
      />,
    );
    expect(screen.getByLabelText("Working")).toHaveTextContent("Searching all 2 documents…");
  });
});
