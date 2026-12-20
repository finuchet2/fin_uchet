import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react"
import { createPortal } from "react-dom"
import { CircleHelp } from "lucide-react"

type Placement = "top" | "bottom" | "left" | "right"

interface ContextTooltipProps {
  content: ReactNode
  label?: string
  placement?: Placement
  className?: string
  tone?: "light" | "dark"
}

export const ACCOUNTING_TOOLTIPS = {
  accrualDate: (
    <div className="context-tooltip__content">
      <strong>Дата начисления</strong>
      <p>
        Дата начисления показывает, к какому периоду относится доход или расход. Она помогает учитывать
        финансовые результаты в том месяце, к которому относится операция, даже если деньги поступили
        или были списаны в другое время.
      </p>
      <div className="context-tooltip__example">
        <strong>Пример:</strong>
        <p>
          25 октября вы оплатили аренду помещения за ноябрь. Укажите 30 ноября — расход относится к ноябрю.
        </p>
      </div>
    </div>
  ),
  factDate: (
    <div className="context-tooltip__content">
      <strong>Дата факта</strong>
      <p>
        Дата факта — это день, когда деньги действительно поступили на ваш счёт или были списаны с него.
      </p>
      <div className="context-tooltip__example">
        <strong>Пример:</strong>
        <p>
          25 октября вы оплатили аренду за ноябрь. Укажите 25 октября — день, когда вы совершили оплату.
        </p>
      </div>
    </div>
  ),
  accrualMethod: (
    <div className="context-tooltip__content">
      <strong>Метод начисления</strong>
      <p>
        Доходы и расходы учитываются в том периоде, к которому они относятся, независимо от даты
        поступления или списания денег.
      </p>
      <div className="context-tooltip__example">
        <strong>Пример:</strong>
        <p>
          Вы оплатили аренду за ноябрь 25 октября. При методе начисления расход будет учтён в ноябре.
        </p>
      </div>
    </div>
  ),
  cashMethod: (
    <div className="context-tooltip__content">
      <strong>Кассовый метод</strong>
      <p>
        Доходы и расходы учитываются по дате фактического поступления или списания денег.
      </p>
      <div className="context-tooltip__example">
        <strong>Пример:</strong>
        <p>
          Вы оплатили аренду за ноябрь 25 октября. При кассовом методе расход будет учтён в октябре.
        </p>
      </div>
    </div>
  ),
  operationDatesOverview: (
    <div className="context-tooltip__content">
      <strong>Как правильно указать даты?</strong>
      <p>У операции могут быть две даты:</p>
      <ul>
        <li>Дата начисления — когда доход или расход относится к финансовому периоду.</li>
        <li>Дата факта — когда деньги действительно поступили или были потрачены.</li>
      </ul>
      <div className="context-tooltip__example">
        <strong>Например, если 25 октября вы оплатили аренду за ноябрь:</strong>
        <ul>
          <li>Дата начисления — 30 ноября.</li>
          <li>Дата факта — 25 октября.</li>
        </ul>
      </div>
      <p>Это позволяет правильно учитывать операции при разных методах учёта.</p>
    </div>
  ),
  accountingMethodOverview: (
    <div className="context-tooltip__content">
      <strong>Какой метод выбрать?</strong>
      <p>
        Метод начисления показывает доходы и расходы в периоде, к которому они относятся.
      </p>
      <p>
        Кассовый метод показывает движение денег по датам фактических поступлений и списаний.
      </p>
      <p>
        Выбирайте метод в зависимости от того, какой финансовый результат хотите посмотреть.
      </p>
    </div>
  ),
}

export default function ContextTooltip({
  content,
  label = "Показать подсказку",
  placement = "top",
  className,
  tone = "light",
}: ContextTooltipProps) {
  const id = useId()
  const rootRef = useRef<HTMLSpanElement>(null)
  const tooltipRef = useRef<HTMLDivElement>(null)
  const [open, setOpen] = useState(false)
  const [pinned, setPinned] = useState(false)
  const [position, setPosition] = useState({ top: 0, left: 0, placement })

  useEffect(() => {
    if (!open) return

    const closeOnPointerDown = (event: PointerEvent) => {
      const target = event.target as Node
      if (!rootRef.current?.contains(target) && !tooltipRef.current?.contains(target)) {
        setPinned(false)
        setOpen(false)
      }
    }
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setPinned(false)
        setOpen(false)
        rootRef.current?.querySelector("button")?.focus()
      }
    }

    document.addEventListener("pointerdown", closeOnPointerDown)
    document.addEventListener("keydown", closeOnEscape)
    return () => {
      document.removeEventListener("pointerdown", closeOnPointerDown)
      document.removeEventListener("keydown", closeOnEscape)
    }
  }, [open])

  useLayoutEffect(() => {
    if (!open) return

    const updatePosition = () => {
      const anchor = rootRef.current
      const tooltip = tooltipRef.current
      if (!anchor || !tooltip) return

      const anchorRect = anchor.getBoundingClientRect()
      const tooltipRect = tooltip.getBoundingClientRect()
      const gap = 8
      const edge = 8
      const viewportWidth = document.documentElement.clientWidth
      const viewportHeight = document.documentElement.clientHeight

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
      }

      const fitsPrimaryAxis = (candidate: { top: number; left: number }, side: Placement) =>
        side === "top" || side === "bottom"
          ? candidate.top >= edge && candidate.top + tooltipRect.height <= viewportHeight - edge
          : candidate.left >= edge && candidate.left + tooltipRect.width <= viewportWidth - edge

      const order: Placement[] =
        placement === "top"
          ? ["top", "bottom", "right", "left"]
          : placement === "bottom"
            ? ["bottom", "top", "right", "left"]
            : placement === "left"
              ? ["left", "right", "top", "bottom"]
              : ["right", "left", "top", "bottom"]

      const nextPlacement = order.find((item) => fitsPrimaryAxis(candidates[item], item)) ?? placement
      const candidate = candidates[nextPlacement]
      setPosition({
        top: Math.max(edge, Math.min(candidate.top, viewportHeight - tooltipRect.height - edge)),
        left: Math.max(edge, Math.min(candidate.left, viewportWidth - tooltipRect.width - edge)),
        placement: nextPlacement,
      })
    }

    updatePosition()
    window.addEventListener("resize", updatePosition)
    window.addEventListener("scroll", updatePosition, true)
    return () => {
      window.removeEventListener("resize", updatePosition)
      window.removeEventListener("scroll", updatePosition, true)
    }
  }, [open, placement])

  const toggle = (event: React.MouseEvent<HTMLButtonElement>) => {
    event.preventDefault()
    event.stopPropagation()
    setOpen((current) => {
      if (current && pinned) {
        setPinned(false)
        return false
      }
      setPinned(true)
      return true
    })
  }

  return (
    <span
      ref={rootRef}
      className={`context-tooltip${tone === "dark" ? " context-tooltip--dark" : ""}${className ? ` ${className}` : ""}`}
      onMouseEnter={() => {
        if (typeof window !== "undefined" && window.matchMedia("(hover: hover)").matches) {
          setOpen(true)
        }
      }}
      onMouseLeave={() => {
        if (!pinned) setOpen(false)
      }}
    >
      <button
        type="button"
        className="context-tooltip__trigger"
        aria-label={label}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        onClick={toggle}
        onFocus={() => {
          if (typeof window !== "undefined" && window.matchMedia("(hover: hover)").matches) {
            setOpen(true)
          }
        }}
        onBlur={(event) => {
          if (!pinned && !tooltipRef.current?.contains(event.relatedTarget as Node | null)) {
            setOpen(false)
          }
        }}
      >
        <CircleHelp size={15} aria-hidden="true" />
      </button>
      {open && typeof document !== "undefined"
        ? createPortal(
            <div
              ref={tooltipRef}
              id={id}
              role="tooltip"
              className={`context-tooltip__popover context-tooltip__popover--${position.placement}`}
              style={{ top: position.top, left: position.left }}
              onMouseEnter={() => {
                if (typeof window !== "undefined" && window.matchMedia("(hover: hover)").matches) {
                  setOpen(true)
                }
              }}
              onMouseLeave={() => {
                if (!pinned) setOpen(false)
              }}
            >
              {content}
            </div>,
            document.body,
          )
        : null}
    </span>
  )
}
