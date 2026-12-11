import { useMemo, useState } from "react";
import { formatThresholdCurrency } from "./currency";

export type ChartOperationType = "income" | "expense" | "tax";
export type ChartPeriodType = "month" | "quarter" | "year";
export type ChartAccountingMethod = "pnl" | "cashflow";

export interface ChartOperation {
  id: string;
  type: ChartOperationType;
  category: string;
  project: string;
  date: string;
  periodDate: string;
  comment: string;
  amount: number;
  paidByPersonalFunds?: boolean;
}

interface FinancialChartsProps {
  filteredOperations: ChartOperation[];
  periodOperations: ChartOperation[];
  periodType: ChartPeriodType;
  selectedPeriod: string;
  accountingMethod: ChartAccountingMethod;
  periodLabelText: string;
}

const INCOME_PALETTE = ["#1f8f63", "#2b9e76", "#3eb489", "#62c49f", "#8ad4b7", "#a9e2cb"];
const EXPENSE_PALETTE = ["#d64545", "#e05f4b", "#eb7b54", "#245c9c", "#4b83bf", "#7fa8d4"];
const SHORT_MONTHS_RU = ["Янв", "Фев", "Мар", "Апр", "Май", "Июн", "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"];

function roundMoney(value: number): number {
  const rounded = Math.round((value + Number.EPSILON) * 100) / 100;
  return Object.is(rounded, -0) ? 0 : rounded;
}

function parseUiDate(value: string): Date | null {
  const match = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(value);
  if (!match) return null;
  const day = Number(match[1]);
  const month = Number(match[2]);
  const year = Number(match[3]);
  const date = new Date(year, month - 1, day);
  if (
    date.getFullYear() !== year ||
    date.getMonth() !== month - 1 ||
    date.getDate() !== day
  ) {
    return null;
  }
  return date;
}

function formatMoney(value: number, signed = false): string {
  return formatThresholdCurrency(roundMoney(value), signed).display;
}

function formatExactMoney(value: number, signed = false): string {
  return formatThresholdCurrency(roundMoney(value), signed).exact;
}

function formatAxisTick(value: number): string {
  if (value <= 0) return "0";
  if (value >= 1_000_000) {
    const m = value / 1_000_000;
    return `${Number.isInteger(m) ? m : m.toFixed(1).replace(".", ",")}M`;
  }
  if (value >= 1_000) {
    const k = value / 1_000;
    return `${Number.isInteger(k) ? k : k.toFixed(1).replace(".", ",")}k`;
  }
  return String(Math.round(value));
}

function buildMonthKeysWindow(periodType: ChartPeriodType, selectedPeriod: string): string[] {
  if (periodType === "year") {
    const year = Number(selectedPeriod);
    if (!Number.isInteger(year)) return [];
    return Array.from({ length: 12 }, (_, idx) => `${year}-${String(idx + 1).padStart(2, "0")}`);
  }
  if (periodType === "quarter") {
    const [yearRaw, qRaw] = selectedPeriod.split("-Q");
    const year = Number(yearRaw);
    const quarter = Number(qRaw);
    if (!Number.isInteger(year) || !Number.isInteger(quarter)) return [];
    const startMonth = (quarter - 1) * 3 + 1;
    return [0, 1, 2].map((offset) => `${year}-${String(startMonth + offset).padStart(2, "0")}`);
  }
  const [yearRaw, monthRaw] = selectedPeriod.split("-");
  const year = Number(yearRaw);
  const month = Number(monthRaw);
  if (!Number.isInteger(year) || !Number.isInteger(month)) return [];
  const keys: string[] = [];
  for (let offset = -5; offset <= 0; offset += 1) {
    const d = new Date(year, month - 1 + offset, 1);
    keys.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`);
  }
  return keys;
}

function monthShortLabel(key: string): string {
  const [yearRaw, monthRaw] = key.split("-");
  const monthIndex = Number(monthRaw) - 1;
  const label = SHORT_MONTHS_RU[monthIndex] ?? key;
  return monthIndex === 0 ? `${label} ${yearRaw.slice(-2)}` : label;
}

function monthFullLabel(key: string): string {
  const [yearRaw, monthRaw] = key.split("-");
  const year = Number(yearRaw);
  const month = Number(monthRaw);
  if (!Number.isInteger(year) || !Number.isInteger(month)) return key;
  const formatted = new Intl.DateTimeFormat("ru-RU", { month: "long", year: "numeric" }).format(
    new Date(year, month - 1, 1),
  );
  return formatted.charAt(0).toLocaleUpperCase("ru-RU") + formatted.slice(1);
}

interface CategorySlice {
  name: string;
  amount: number;
  share: number;
  color: string;
}

function buildCategorySlices(
  operations: ChartOperation[],
  type: "income" | "expense",
  palette: string[],
): { total: number; slices: CategorySlice[] } {
  const map = new Map<string, number>();
  let total = 0;
  for (const op of operations) {
    if (op.type !== type) continue;
    const amount = Math.abs(op.amount);
    if (amount <= 0) continue;
    total = roundMoney(total + amount);
    const key = op.category || "Без категории";
    map.set(key, roundMoney((map.get(key) ?? 0) + amount));
  }
  const entries = [...map.entries()].sort((a, b) => b[1] - a[1]);
  const slices = entries.map(([name, amount], index) => ({
    name,
    amount,
    share: total > 0 ? roundMoney((amount / total) * 100) : 0,
    color: palette[index % palette.length],
  }));
  return { total, slices };
}

function CategoryDonutPanel({
  title,
  emptyText,
  total,
  slices,
  accentClass,
}: {
  title: string;
  emptyText: string;
  total: number;
  slices: CategorySlice[];
  accentClass: "income" | "expense";
}) {
  const [activeIndex, setActiveIndex] = useState<number | null>(null);
  const radius = 56;
  const circumference = 2 * Math.PI * radius;

  const segments = useMemo(() => {
    if (total <= 0 || slices.length === 0) return [];
    let accumulatedFraction = 0;
    return slices.map((slice, index) => {
      const fraction = slice.amount / total;
      const strokeLength = fraction * circumference;
      const gap = slices.length > 1 ? Math.min(2.5, strokeLength * 0.25) : 0;
      const dashLength = Math.max(0.5, strokeLength - gap);
      const dashOffset = -accumulatedFraction * circumference;
      accumulatedFraction += fraction;
      return {
        ...slice,
        index,
        dashArray: `${dashLength} ${circumference}`,
        dashOffset,
      };
    });
  }, [slices, total, circumference]);

  const activeSlice = activeIndex !== null ? slices[activeIndex] ?? null : null;

  return (
    <div className={`analytics-donut-panel analytics-donut-panel--${accentClass}`}>
      <div className="analytics-donut-panel__head">
        <h4>{title}</h4>
        <span title={formatExactMoney(total)}>{formatMoney(total)}</span>
      </div>

      {slices.length === 0 || total <= 0 ? (
        <div className="analytics-empty analytics-empty--compact">
          <p>{emptyText}</p>
        </div>
      ) : (
        <div className="analytics-donut-body">
          <div className="analytics-donut-wrap">
            <svg
              viewBox="0 0 160 160"
              className="analytics-donut-svg"
              role="img"
              aria-label={`${title}: всего ${formatExactMoney(total)}`}
            >
              <circle
                cx="80"
                cy="80"
                r={radius}
                fill="none"
                stroke="#eef3f8"
                strokeWidth="22"
              />
              <g transform="rotate(-90 80 80)">
                {segments.map((segment) => {
                  const isActive = activeIndex === segment.index;
                  const dimmed = activeIndex !== null && !isActive;
                  return (
                    <circle
                      key={segment.name}
                      cx="80"
                      cy="80"
                      r={radius}
                      fill="none"
                      stroke={segment.color}
                      strokeWidth={isActive ? 25 : 22}
                      strokeDasharray={segment.dashArray}
                      strokeDashoffset={segment.dashOffset}
                      opacity={dimmed ? 0.35 : 1}
                      style={{ cursor: "pointer", transition: "opacity .16s ease, stroke-width .16s ease" }}
                      onMouseEnter={() => setActiveIndex(segment.index)}
                      onMouseLeave={() => setActiveIndex(null)}
                    >
                      <title>{`${segment.name}: ${formatExactMoney(segment.amount)} (${segment.share.toLocaleString("ru-RU")}%)`}</title>
                    </circle>
                  );
                })}
              </g>
            </svg>
            <div className="analytics-donut-center">
              <small>{activeSlice ? `${activeSlice.share.toLocaleString("ru-RU")}%` : "Всего"}</small>
              <strong title={formatExactMoney(activeSlice ? activeSlice.amount : total)}>
                {formatMoney(activeSlice ? activeSlice.amount : total)}
              </strong>
            </div>
          </div>

          <ul className="analytics-legend">
            {slices.map((slice, index) => (
              <li
                key={slice.name}
                className={activeIndex === index ? "is-active" : undefined}
                onMouseEnter={() => setActiveIndex(index)}
                onMouseLeave={() => setActiveIndex(null)}
              >
                <span className="analytics-legend__label">
                  <i style={{ background: slice.color }} aria-hidden="true" />
                  <span>{slice.name}</span>
                </span>
                <span className="analytics-legend__values">
                  <strong title={formatExactMoney(slice.amount)}>{formatMoney(slice.amount)}</strong>
                  <small>{slice.share.toLocaleString("ru-RU", { maximumFractionDigits: 1 })}%</small>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export default function FinancialCharts({
  filteredOperations,
  periodOperations,
  periodType,
  selectedPeriod,
  accountingMethod,
  periodLabelText,
}: FinancialChartsProps) {
  const incomeBreakdown = useMemo(
    () => buildCategorySlices(periodOperations, "income", INCOME_PALETTE),
    [periodOperations],
  );
  const expenseBreakdown = useMemo(
    () => buildCategorySlices(periodOperations, "expense", EXPENSE_PALETTE),
    [periodOperations],
  );

  const monthSeries = useMemo(() => {
    const keys = buildMonthKeysWindow(periodType, selectedPeriod);
    const buckets = new Map<string, { income: number; expense: number; tax: number }>();
    for (const key of keys) {
      buckets.set(key, { income: 0, expense: 0, tax: 0 });
    }
    for (const op of filteredOperations) {
      const parsed = parseUiDate(accountingMethod === "pnl" ? op.periodDate : op.date);
      if (!parsed) continue;
      const monthKey = `${parsed.getFullYear()}-${String(parsed.getMonth() + 1).padStart(2, "0")}`;
      const bucket = buckets.get(monthKey);
      if (!bucket) continue;
      const amount = Math.abs(op.amount);
      bucket[op.type] = roundMoney(bucket[op.type] + amount);
    }
    return keys.map((key) => {
      const values = buckets.get(key) ?? { income: 0, expense: 0, tax: 0 };
      return {
        key,
        shortLabel: monthShortLabel(key),
        fullLabel: monthFullLabel(key),
        income: values.income,
        expense: values.expense,
        tax: values.tax,
        profit: roundMoney(values.income - values.expense - values.tax),
      };
    });
  }, [filteredOperations, periodType, selectedPeriod, accountingMethod]);

  const hasMonthlyData = useMemo(
    () => monthSeries.some((item) => item.income > 0 || item.expense > 0 || item.tax > 0),
    [monthSeries],
  );

  const [hoveredMonthKey, setHoveredMonthKey] = useState<string | null>(null);
  const activeMonthItem = useMemo(() => {
    if (hoveredMonthKey) {
      const found = monthSeries.find((item) => item.key === hoveredMonthKey);
      if (found) return found;
    }
    if (periodType === "month") {
      const current = monthSeries.find((item) => item.key === selectedPeriod);
      if (current) return current;
    }
    return (
      [...monthSeries].reverse().find((item) => item.income > 0 || item.expense > 0 || item.tax > 0) ??
      monthSeries[monthSeries.length - 1] ??
      null
    );
  }, [hoveredMonthKey, monthSeries, periodType, selectedPeriod]);

  const projectRows = useMemo(() => {
    const map = new Map<string, { income: number; expense: number; tax: number }>();
    for (const op of periodOperations) {
      const key = op.project.trim() || "Без проекта";
      const existing = map.get(key) ?? { income: 0, expense: 0, tax: 0 };
      existing[op.type] = roundMoney(existing[op.type] + Math.abs(op.amount));
      map.set(key, existing);
    }
    return [...map.entries()]
      .map(([name, values]) => ({
        name,
        income: values.income,
        expense: values.expense,
        tax: values.tax,
        profit: roundMoney(values.income - values.expense - values.tax),
        volume: roundMoney(values.income + values.expense + values.tax),
      }))
      .sort((a, b) => b.volume - a.volume);
  }, [periodOperations]);

  const maxProjectBar = useMemo(
    () => Math.max(1, ...projectRows.flatMap((row) => [row.income, row.expense])),
    [projectRows],
  );

  const chartWidth = 640;
  const chartHeight = 230;
  const padLeft = 48;
  const padRight = 14;
  const padTop = 16;
  const padBottom = 34;
  const plotWidth = chartWidth - padLeft - padRight;
  const plotHeight = chartHeight - padTop - padBottom;
  const maxBarValue = Math.max(1, ...monthSeries.flatMap((item) => [item.income, item.expense]));

  return (
    <section className="analytics-charts" aria-label="Диаграммы финансовой аналитики">
      <div className="analytics-charts__top">
        {/* 1. Структура доходов и расходов по категориям */}
        <article className="analytics-card analytics-card--structure">
          <div className="analytics-card__head">
            <div>
              <p className="analytics-card__eyebrow">СТРУКТУРА</p>
              <h3>Доходы и расходы по категориям</h3>
            </div>
            <span className="analytics-card__badge">{periodLabelText}</span>
          </div>
          <div className="analytics-donut-grid">
            <CategoryDonutPanel
              title="Доходы"
              emptyText="Нет доходов за выбранный период"
              total={incomeBreakdown.total}
              slices={incomeBreakdown.slices}
              accentClass="income"
            />
            <CategoryDonutPanel
              title="Расходы"
              emptyText="Нет расходов за выбранный период"
              total={expenseBreakdown.total}
              slices={expenseBreakdown.slices}
              accentClass="expense"
            />
          </div>
        </article>

        {/* 2. Динамика доходов и расходов по месяцам */}
        <article className="analytics-card analytics-card--dynamics">
          <div className="analytics-card__head">
            <div>
              <p className="analytics-card__eyebrow">ДИНАМИКА ПО МЕСЯЦАМ</p>
              <h3>Доходы и расходы</h3>
            </div>
            <div className="analytics-bar-legend" aria-hidden="true">
              <span><i className="is-income" />Доходы</span>
              <span><i className="is-expense" />Расходы</span>
            </div>
          </div>

          {!hasMonthlyData ? (
            <div className="analytics-empty">
              <p>Нет операций за отображаемый временной диапазон</p>
            </div>
          ) : (
            <>
              <div className="analytics-bars-wrap">
                <svg
                  viewBox={`0 0 ${chartWidth} ${chartHeight}`}
                  className="analytics-bars-svg"
                  role="img"
                  aria-label="Столбчатая диаграмма динамики доходов и расходов по месяцам"
                >
                  {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
                    const y = padTop + plotHeight - ratio * plotHeight;
                    const tickValue = maxBarValue * ratio;
                    return (
                      <g key={ratio}>
                        <line
                          x1={padLeft}
                          y1={y}
                          x2={chartWidth - padRight}
                          y2={y}
                          stroke={ratio === 0 ? "#d2dfec" : "#edf3f9"}
                          strokeWidth="1"
                        />
                        <text
                          x={padLeft - 8}
                          y={y + 4}
                          textAnchor="end"
                          fill="#7c8e9f"
                          fontSize="11"
                        >
                          {formatAxisTick(tickValue)}
                        </text>
                      </g>
                    );
                  })}

                  {monthSeries.map((item, idx) => {
                    const count = Math.max(1, monthSeries.length);
                    const slotWidth = plotWidth / count;
                    const groupCenter = padLeft + slotWidth * idx + slotWidth / 2;
                    const barWidth = Math.max(8, Math.min(20, slotWidth * 0.28));
                    const gap = Math.max(3, Math.min(6, barWidth * 0.25));
                    const incomeHeight = item.income > 0 ? Math.max(3, (item.income / maxBarValue) * plotHeight) : 0;
                    const expenseHeight = item.expense > 0 ? Math.max(3, (item.expense / maxBarValue) * plotHeight) : 0;
                    const isFocused = activeMonthItem?.key === item.key;

                    return (
                      <g
                        key={item.key}
                        style={{ cursor: "pointer" }}
                        onMouseEnter={() => setHoveredMonthKey(item.key)}
                        onMouseLeave={() => setHoveredMonthKey(null)}
                        onClick={() => setHoveredMonthKey(item.key)}
                      >
                        <rect
                          x={padLeft + slotWidth * idx + 2}
                          y={padTop}
                          width={Math.max(1, slotWidth - 4)}
                          height={plotHeight}
                          rx="6"
                          fill={isFocused ? "#f0f6fd" : "transparent"}
                        />
                        <rect
                          x={groupCenter - barWidth - gap / 2}
                          y={padTop + plotHeight - incomeHeight}
                          width={barWidth}
                          height={incomeHeight}
                          rx="4"
                          fill="#1f8f63"
                          opacity={isFocused ? 1 : 0.88}
                        >
                          <title>{`${item.fullLabel} — Доходы: ${formatExactMoney(item.income)}`}</title>
                        </rect>
                        <rect
                          x={groupCenter + gap / 2}
                          y={padTop + plotHeight - expenseHeight}
                          width={barWidth}
                          height={expenseHeight}
                          rx="4"
                          fill="#d64545"
                          opacity={isFocused ? 1 : 0.88}
                        >
                          <title>{`${item.fullLabel} — Расходы: ${formatExactMoney(item.expense)}`}</title>
                        </rect>
                        <text
                          x={groupCenter}
                          y={chartHeight - 10}
                          textAnchor="middle"
                          fill={isFocused ? "#245c9c" : "#6c7f92"}
                          fontWeight={isFocused ? "700" : "500"}
                          fontSize="11"
                        >
                          {item.shortLabel}
                        </text>
                      </g>
                    );
                  })}
                </svg>
              </div>

              {activeMonthItem && (
                <div className="analytics-month-summary" aria-live="polite">
                  <strong>{activeMonthItem.fullLabel}</strong>
                  <div className="analytics-month-summary__metrics">
                    <span className="is-income">
                      Доходы: <b title={formatExactMoney(activeMonthItem.income)}>{formatMoney(activeMonthItem.income)}</b>
                    </span>
                    <span className="is-expense">
                      Расходы: <b title={formatExactMoney(activeMonthItem.expense)}>{formatMoney(activeMonthItem.expense)}</b>
                    </span>
                    <span className="is-tax">
                      Налоги: <b title={formatExactMoney(activeMonthItem.tax)}>{formatMoney(activeMonthItem.tax)}</b>
                    </span>
                    <span className="is-profit">
                      Прибыль: <b title={formatExactMoney(activeMonthItem.profit, true)}>{formatMoney(activeMonthItem.profit, true)}</b>
                    </span>
                  </div>
                </div>
              )}
            </>
          )}
        </article>
      </div>

      {/* 3. Распределение финансовых показателей по проектам */}
      <article className="analytics-card analytics-card--projects">
        <div className="analytics-card__head">
          <div>
            <p className="analytics-card__eyebrow">ПРОЕКТЫ</p>
            <h3>Распределение показателей по проектам</h3>
          </div>
          <span className="analytics-card__badge">{periodLabelText}</span>
        </div>

        {projectRows.length === 0 ? (
          <div className="analytics-empty analytics-empty--compact">
            <p>За выбранный период нет операций по проектам</p>
          </div>
        ) : (
          <div className="analytics-projects-list">
            {projectRows.map((row) => {
              const incomePct = row.income > 0 ? Math.max(3, (row.income / maxProjectBar) * 100) : 0;
              const expensePct = row.expense > 0 ? Math.max(3, (row.expense / maxProjectBar) * 100) : 0;
              return (
                <div className="analytics-project-row" key={row.name}>
                  <div className="analytics-project-row__head">
                    <strong>{row.name}</strong>
                    <span
                      className={`analytics-project-profit ${
                        row.profit > 0 ? "is-positive" : row.profit < 0 ? "is-negative" : ""
                      }`}
                      title={`Прибыль: ${formatExactMoney(row.profit, true)} (Налоги: ${formatExactMoney(row.tax)})`}
                    >
                      Прибыль: {formatMoney(row.profit, true)}
                    </span>
                  </div>
                  <div className="analytics-project-bars">
                    <div className="analytics-project-bar-line">
                      <span className="analytics-project-bar-label">Доходы</span>
                      <div className="analytics-project-bar-track">
                        <div
                          className="analytics-project-bar-fill is-income"
                          style={{ width: `${incomePct}%` }}
                        />
                      </div>
                      <span className="analytics-project-bar-val" title={formatExactMoney(row.income)}>
                        {formatMoney(row.income)}
                      </span>
                    </div>
                    <div className="analytics-project-bar-line">
                      <span className="analytics-project-bar-label">Расходы</span>
                      <div className="analytics-project-bar-track">
                        <div
                          className="analytics-project-bar-fill is-expense"
                          style={{ width: `${expensePct}%` }}
                        />
                      </div>
                      <span className="analytics-project-bar-val" title={formatExactMoney(row.expense)}>
                        {formatMoney(row.expense)}
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </article>
    </section>
  );
}
