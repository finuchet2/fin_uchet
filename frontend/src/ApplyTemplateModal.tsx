import { useEffect, useRef, useState } from "react"
import { AlertTriangle, Check, Layers, X } from "lucide-react"
import { financeApi, type ApiCategory } from "./api/financeApi"
import { INDUSTRY_PROJECT_TEMPLATES } from "./data/projectTemplates"
import { buildResolvedSeeds, previewTemplateLocally } from "./services/templateMatcher"
import type {
  IndustryProjectTemplate,
  TemplateMatchItem,
  TemplatePreviewResponse,
  TemplateResolution,
} from "./types/templates"

interface ApplyTemplateModalProps {
  projectId: number
  projectName: string
  templates?: IndustryProjectTemplate[]
  existingCategories: ApiCategory[]
  onClose: () => void
  onApplied: (summaryText: string) => void | Promise<void>
}

const MATCH_STATUS_LABEL: Record<TemplateMatchItem["status"], string> = {
  already_attached: "Уже подключена",
  matched_system: "Системная статья",
  matched_user: "Будет использована повторно",
  suggested_equivalent: "Подтвердите соответствие",
  ambiguous: "Требуется выбор",
  will_create: "Новая статья",
}

const TYPE_LABEL: Record<"INCOME" | "EXPENSE" | "TAX", string> = {
  INCOME: "Доход",
  EXPENSE: "Расход",
  TAX: "Налог",
}

export default function ApplyTemplateModal({
  projectId,
  projectName,
  templates = INDUSTRY_PROJECT_TEMPLATES,
  existingCategories,
  onClose,
  onApplied,
}: ApplyTemplateModalProps) {
  const availableTemplates = templates.length > 0 ? templates : INDUSTRY_PROJECT_TEMPLATES
  const [selectedCode, setSelectedCode] = useState(availableTemplates[0].id)
  const [preview, setPreview] = useState<TemplatePreviewResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [applying, setApplying] = useState(false)
  const [error, setError] = useState("")
  const [resolutions, setResolutions] = useState<Record<string, TemplateResolution>>({})
  const mouseDownOnBackdropRef = useRef(false)

  const selectedTemplate =
    availableTemplates.find((item) => item.id === selectedCode) ?? availableTemplates[0]

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.stopPropagation()
        onClose()
      }
    }
    document.addEventListener("keydown", onKeyDown, true)
    return () => document.removeEventListener("keydown", onKeyDown, true)
  }, [onClose])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError("")
    setResolutions({})

    const loadPreview = async () => {
      try {
        const remote = await financeApi.previewProjectTemplate(projectId, selectedCode)
        if (!cancelled) setPreview(remote)
      } catch {
        // Fallback на локальный расчёт, если бэкенд ещё не обновлён до /templates/*/preview.
        try {
          const projectCats = await financeApi.getCategories(projectId, true)
          const attachedIds = new Set(projectCats.map((item) => item.id))
          if (!cancelled) {
            setPreview(
              previewTemplateLocally(selectedTemplate, existingCategories, attachedIds, projectId),
            )
          }
        } catch {
          if (!cancelled) {
            setPreview(
              previewTemplateLocally(selectedTemplate, existingCategories, new Set(), projectId),
            )
          }
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    void loadPreview()
    return () => {
      cancelled = true
    }
  }, [projectId, selectedCode, selectedTemplate, existingCategories])

  const handleApply = async () => {
    if (!preview) return
    setApplying(true)
    setError("")
    try {
      const result = await financeApi.applyProjectTemplate(projectId, selectedCode, {
        resolutions,
      })
      const addedCount = result.attached.length + result.reused.length
      const skippedCount = result.skipped.length
      const msg =
        addedCount > 0
          ? `Шаблон «${selectedTemplate.name}» применён: подключено ${addedCount}, уже было ${result.already_attached.length}${skippedCount ? `, пропущено ${skippedCount}` : ""}`
          : `Все статьи шаблона «${selectedTemplate.name}» уже подключены (дубли не созданы)`
      await onApplied(msg)
      onClose()
    } catch {
      // Fallback для старой версии API без POST /templates/{code}/apply
      try {
        const seeds = buildResolvedSeeds(selectedTemplate, preview, resolutions)
        let added = 0
        for (const seed of seeds) {
          try {
            await financeApi.createProjectCategory(projectId, {
              name: seed.name,
              type: seed.type,
              is_active: true,
            })
            added += 1
          } catch {
            // Пропускаем уже существующие статьи без создания дублей
          }
        }
        await onApplied(
          added > 0
            ? `Шаблон «${selectedTemplate.name}» подключён к проекту «${projectName}»: добавлено ${added}`
            : `Новые статьи не потребовались — категории шаблона уже есть в проекте «${projectName}»`,
        )
        onClose()
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : "Не удалось применить шаблон")
      }
    } finally {
      setApplying(false)
    }
  }

  const requiresChoiceItems = preview?.items.filter((item) => item.requires_user_choice) ?? []

  return (
    <div
      className="directory-modal project-wizard-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="apply-template-title"
      onMouseDown={(event) => {
        mouseDownOnBackdropRef.current = event.target === event.currentTarget
      }}
      onClick={(event) => {
        const shouldClose = mouseDownOnBackdropRef.current && event.target === event.currentTarget
        mouseDownOnBackdropRef.current = false
        if (shouldClose) onClose()
      }}
    >
      <div
        className="directory-modal__card project-categories-modal"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="project-wizard__head">
          <div>
            <p className="auth-kicker">Единый системный справочник</p>
            <h3 id="apply-template-title">Подключить шаблон к «{projectName}»</h3>
          </div>
          <button type="button" className="icon-button" aria-label="Закрыть" onClick={onClose}>
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <div className="project-categories-modal__body">
          <div className="directory-tabs" role="tablist" aria-label="Выбор отраслевого шаблона">
            {availableTemplates.map((tmpl) => (
              <button
                key={tmpl.id}
                type="button"
                role="tab"
                aria-selected={tmpl.id === selectedCode}
                className={tmpl.id === selectedCode ? "is-active" : ""}
                onClick={() => setSelectedCode(tmpl.id)}
              >
                {tmpl.name}
              </button>
            ))}
          </div>

          {error && <p className="directory-error">{error}</p>}

          {loading || !preview ? (
            <div className="project-categories-empty">
              <Layers size={20} aria-hidden="true" />
              <p>Сопоставляем статьи шаблона с вашим справочником…</p>
            </div>
          ) : (
            <>
              <div className="template-match-summary">
                <span>Уже подключено: <b>{preview.summary.already_attached}</b></span>
                <span>Системных: <b>{preview.summary.matched_system}</b></span>
                <span>Повторно: <b>{preview.summary.matched_user}</b></span>
                <span>
                  Требуют выбора:{" "}
                  <b>{preview.summary.suggested_equivalent + preview.summary.ambiguous}</b>
                </span>
              </div>

              {requiresChoiceItems.length > 0 && (
                <section className="template-resolution-box">
                  <header className="template-resolution-box__head">
                    <AlertTriangle size={16} aria-hidden="true" />
                    <div>
                      <strong>Требуется подтверждение ({requiresChoiceItems.length})</strong>
                      <p>
                        Неоднозначные и похожие статьи не объединяются автоматически — выберите действие для каждой строки.
                      </p>
                    </div>
                  </header>
                  <div className="template-resolution-list">
                    {requiresChoiceItems.map((item) => {
                      const key = item.template_item.system_code || item.template_item.name.toLowerCase()
                      const selected = resolutions[key]
                      return (
                        <div className="template-resolution-item" key={key}>
                          <div className="template-resolution-item__title">
                            <strong>{item.template_item.name}</strong>
                            <span className={`template-match-badge template-match-badge--${item.status}`}>
                              {MATCH_STATUS_LABEL[item.status]}
                            </span>
                          </div>
                          <div className="template-resolution-choices">
                            {item.candidates.map((cand) => {
                              const active =
                                selected?.action === "use_existing" &&
                                selected.category_id === cand.id
                              return (
                                <button
                                  key={cand.id}
                                  type="button"
                                  className={`template-choice-btn${active ? " is-active" : ""}`}
                                  onClick={() =>
                                    setResolutions((curr) => ({
                                      ...curr,
                                      [key]: { action: "use_existing", category_id: cand.id },
                                    }))
                                  }
                                >
                                  Использовать «{cand.name}»
                                </button>
                              )
                            })}
                            {item.system_category && (
                              <button
                                type="button"
                                className={`template-choice-btn${selected?.action === "use_system" ? " is-active" : ""}`}
                                onClick={() =>
                                  setResolutions((curr) => ({
                                    ...curr,
                                    [key]: { action: "use_system" },
                                  }))
                                }
                              >
                                Системная «{item.system_category.name}»
                              </button>
                            )}
                            <button
                              type="button"
                              className={`template-choice-btn${selected?.action === "skip" ? " is-active" : ""}`}
                              onClick={() =>
                                setResolutions((curr) => ({
                                  ...curr,
                                  [key]: { action: "skip" },
                                }))
                              }
                            >
                              Пропустить
                            </button>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                </section>
              )}

              <div className="template-match-list">
                {preview.items.map((item) => {
                  const key = item.template_item.system_code || item.template_item.name
                  return (
                    <div className="template-match-row" key={key}>
                      <div className="template-match-row__copy">
                        <strong>{item.template_item.name}</strong>
                        <small>
                          {TYPE_LABEL[item.template_item.type]}
                          {item.template_item.description ? ` • ${item.template_item.description}` : ""}
                        </small>
                      </div>
                      <span className={`template-match-badge template-match-badge--${item.status}`}>
                        {MATCH_STATUS_LABEL[item.status]}
                      </span>
                    </div>
                  )
                })}
              </div>
            </>
          )}
        </div>

        <div className="project-wizard__footer">
          <button type="button" className="directory-btn directory-btn--ghost" onClick={onClose}>
            Отмена
          </button>
          <button
            type="button"
            className="directory-btn directory-btn--primary"
            disabled={loading || applying || !preview}
            onClick={() => void handleApply()}
          >
            <Check size={15} aria-hidden="true" />
            <span>{applying ? "Применяем…" : "Применить шаблон"}</span>
          </button>
        </div>
      </div>
    </div>
  )
}
