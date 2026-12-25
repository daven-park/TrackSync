import { act, render, renderHook } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { useElementWidth } from "./use-element-width";

afterEach(() => {
  vi.unstubAllGlobals();
});

function WidthProbe() {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  return <div ref={ref}>{String(width)}</div>;
}

it("reports the observed width or null", () => {
  vi.stubGlobal("ResizeObserver", undefined);
  const unsupported = render(<WidthProbe />);
  expect(unsupported.getByText("null")).toBeInTheDocument();
  unsupported.unmount();

  const observe = vi.fn();
  const disconnect = vi.fn();
  let notify: (width: number) => void;
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe = observe;
      disconnect = disconnect;

      constructor(callback: (entries: { contentRect: { width: number } }[]) => void) {
        notify = (width) => callback([{ contentRect: { width } }]);
      }
    },
  );

  const detached = renderHook(() => useElementWidth());
  expect(detached.result.current[1]).toBeNull();
  expect(observe).not.toHaveBeenCalled();
  detached.unmount();

  const probe = render(<WidthProbe />);
  const element = probe.getByText("null");
  expect(observe).toHaveBeenCalledWith(element);
  act(() => notify(374.6));
  expect(element.textContent).toBe("375");
  act(() => notify(1440));
  expect(element.textContent).toBe("1440");
  probe.unmount();
  expect(disconnect).toHaveBeenCalledTimes(1);
});
