import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { CircleHelp } from "lucide-react";

type Placement = "top" | "bottom" | "left" | "right";

interface ContextTooltipProps {
  content: ReactNode;
  label?: string;
  placement?: Placement;
  className?: string;
}

export default function ContextTooltip({
  content,
  label = "Показать подсказку",
  placement = "top",
  className,
}: ContextTooltipProps) {
  const id = useId();
  const rootRef = useRef<HTMLSpanElement>(null);
  const tooltipRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const [position, setPosition] = useState({ top: 0, left: 0, placement });

  useEffect(() => {
    if (!open) return;

    const closeOnPointerDown = (event: PointerEvent) => {
      const target = event.target as Node;
      if (!rootRef.current?.contains(target) && !tooltipRef.current?.contains(target)) {
        setPinned(false);
        setOpen(false);
      }
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setPinned(false);
        setOpen(false);
        rootRef.current?.querySelector("button")?.focus();
      }
    };

    document.addEventListener("pointerdown", closeOnPointerDown);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnPointerDown);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  useLayoutEffect(() => {
    if (!open) return;

    const updatePosition = () => {
      const anchor = rootRef.current;
      const tooltip = tooltipRef.current;
      if (!anchor || !tooltip) return;

      const anchorRect = anchor.getBoundingClientRect();
      const tooltipRect = tooltip.getBoundingClientRect();
      const gap = 8;
      const edge = 8;
      const viewportWidth = document.documentElement.clientWidth;
      const viewportHeight = document.documentElement.clientHeight;

      const candidates: Record<Placement, { top: number; left: number }> = {
        top: {
          top: anchorRect.top - tooltipRect.height - gap,
          left: anchorRect.left + anchorRect.width / 2 - tooltipRect.width / 2,
        },
        bottom: {
          top: anchorRect.bottom + gap,
          left: anchorRect.left + anchorRect.width / 2 - tooltipRect.width / 2,
        },
        left: {
          top: anchorRect.top + anchorRect.height / 2 - tooltipRect.height / 2,
          left: anchorRect.left - tooltipRect.width - gap,
        },
        right: {
          top: anchorRect.top + anchorRect.height / 2 - tooltipRect.height / 2,
          left: anchorRect.right + gap,
        },
      };

      const fitsPrimaryAxis = (candidate: { top: number; left: number }, side: Placement) =>
        side === "top" || side === "bottom"
          ? candidate.top >= edge && candidate.top + tooltipRect.height <= viewportHeight - edge
          : candidate.left >= edge && candidate.left + tooltipRect.width <= viewportWidth - edge;

      const order: Placement[] =
        placement === "top"
          ? ["top", "bottom", "right", "left"]
          : placement === "bottom"
            ? ["bottom", "top", "right", "left"]
            : placement === "left"
              ? ["left", "right", "top", "bottom"]
              : ["right", "left", "top", "bottom"];

      const nextPlacement = order.find((item) => fitsPrimaryAxis(candidates[item], item)) ?? placement;
      const candidate = candidates[nextPlacement];
      setPosition({
        top: Math.max(edge, Math.min(candidate.top, viewportHeight - tooltipRect.height - edge)),
        left: Math.max(edge, Math.min(candidate.left, viewportWidth - tooltipRect.width - edge)),
        placement: nextPlacement,
      });
    };

    updatePosition();
    window.addEventListener("resize", updatePosition);
    window.addEventListener("scroll", updatePosition, true);
    return () => {
      window.removeEventListener("resize", updatePosition);
      window.removeEventListener("scroll", updatePosition, true);
    };
  }, [open, placement]);

  const toggle = () => {
    setOpen((current) => {
      if (current && pinned) {
        setPinned(false);
        return false;
      }
      setPinned(true);
      return true;
    });
  };

  return (
    <span
      ref={rootRef}
      className={`context-tooltip${className ? ` ${className}` : ""}`}
      onMouseEnter={() => {
        if (window.matchMedia("(hover: hover)").matches) setOpen(true);
      }}
      onMouseLeave={() => {
        if (!pinned) setOpen(false);
      }}
    >
      <button
        type="button"
        className="context-tooltip__trigger"
        aria-label={label}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        onClick={toggle}
        onFocus={() => setOpen(true)}
        onBlur={(event) => {
          if (!pinned && !tooltipRef.current?.contains(event.relatedTarget as Node)) setOpen(false);
        }}
      >
        <CircleHelp aria-hidden="true" />
      </button>
      {open &&
        createPortal(
          <div
            ref={tooltipRef}
            id={id}
            role="tooltip"
            className={`context-tooltip__bubble context-tooltip__bubble--${position.placement}`}
            style={{ top: position.top, left: position.left }}
          >
            {content}
          </div>,
          document.body,
        )}
    </span>
  );
}
