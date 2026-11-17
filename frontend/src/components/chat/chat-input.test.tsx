import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ChatInput } from "./chat-input";

describe("<ChatInput />", () => {
  it("sends on Enter and adds a newline on Shift+Enter", async () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} onStop={vi.fn()} isStreaming={false} />);
    const box = screen.getByLabelText("Your question");

    await userEvent.type(box, "first line{Shift>}{Enter}{/Shift}second{Enter}");

    expect(onSend).toHaveBeenCalledWith("first line\nsecond");
    expect(box).toHaveValue("");
  });

  it("does not send blank questions", async () => {
    const onSend = vi.fn();
    render(<ChatInput onSend={onSend} onStop={vi.fn()} isStreaming={false} />);

    await userEvent.type(screen.getByLabelText("Your question"), "   {Enter}");

    expect(onSend).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Send question" })).toBeDisabled();
  });

  it("shows a stop button while streaming", async () => {
    const onStop = vi.fn();
    render(<ChatInput onSend={vi.fn()} onStop={onStop} isStreaming />);

    await userEvent.click(screen.getByRole("button", { name: "Stop answering" }));

    expect(onStop).toHaveBeenCalled();
  });
});
