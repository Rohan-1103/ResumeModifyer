import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Home from "@/app/page";
import { ApiClientError, checkHealth } from "@/lib/api";
import { Button } from "@/components/ui/button";

vi.mock("@/lib/api", async (original) => ({ ...await original<typeof import("@/lib/api")>(), checkHealth: vi.fn() }));
beforeEach(() => { vi.mocked(checkHealth).mockReset(); });
afterEach(() => vi.restoreAllMocks());

describe("foundation root", () => {
  it("U01-T06 renders the root and honestly identifies unavailable tailoring", () => {
    render(<Home />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("your next chapter");
    expect(screen.getByText(/No document has been uploaded or stored/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Check connection" })).toBeEnabled();
    expect(checkHealth).not.toHaveBeenCalled();
  });
  it("shows loading, prevents duplicate requests and reports success", async () => {
    let resolve!: () => void;
    vi.mocked(checkHealth).mockReturnValue(new Promise<void>((done) => { resolve = done; }));
    render(<Home />);
    fireEvent.click(screen.getByRole("button", { name: "Check connection" }));
    expect(screen.getByRole("button", { name: "Checking…" })).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("Checking connection");
    await act(async () => resolve());
    expect(screen.getByRole("status")).toHaveTextContent("Service connected");
  });
  it.each([new ApiClientError("NETWORK_ERROR"), new Error("private-unexpected-detail")])("shows a safe retry state", async (error) => {
    vi.mocked(checkHealth).mockRejectedValue(error);
    render(<Home />);
    fireEvent.click(screen.getByRole("button", { name: "Check connection" }));
    expect(await screen.findByText("The service is unavailable. Please try again.")).toBeInTheDocument();
    expect(screen.queryByText("private-unexpected-detail")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Check connection" })).toBeEnabled();
  });
  it("cancels outstanding checks on unmount", () => {
    vi.mocked(checkHealth).mockReturnValue(new Promise(() => {}));
    const view = render(<Home />);
    fireEvent.click(screen.getByRole("button", { name: "Check connection" }));
    const signal = vi.mocked(checkHealth).mock.calls[0][0];
    view.unmount();
    expect(signal?.aborted).toBe(true);
  });
  it("keeps shadcn button composition and native behavior", () => {
    render(<><Button>Native</Button><Button asChild><a href="#main">Link</a></Button></>);
    expect(screen.getByRole("button", { name: "Native" })).toHaveAttribute("type", "button");
    expect(screen.getByRole("link", { name: "Link" })).not.toHaveAttribute("type");
  });
});
