import type { ApiCategory, ApiCategorySeed, ApiTemplateDto } from "../api/financeApi"
import { INDUSTRY_PROJECT_TEMPLATES } from "../data/projectTemplates"
import type {
  IndustryProjectTemplate,
  IndustryTemplateId,
  ProjectTemplateCategory,
  TemplateMatchCategoryDto,
  TemplateMatchItem,
  TemplatePreviewResponse,
  TemplatePreviewSummary,
  TemplateResolution,
} from "../types/templates"

export function normalizeCategoryName(name: string): string {
  return (name || "").trim().toLowerCase().replace(/\s+/g, " ")
}

function pairKey(a: string, b: string): string {
  const na = normalizeCategoryName(a)
  const nb = normalizeCategoryName(b)
  return na < nb ? `${na}||${nb}` : `${nb}||${na}`
}

/**
 * Пары возможных эквивалентов (требуют подтверждения пользователя перед повторным использованием).
 */
export const SUGGESTED_EQUIVALENT_PAIRS = new Set<string>([
  pairKey("интернет", "интернет и связь"),
  pairKey("коммуналка", "коммунальные услуги"),
])

/**
 * Пары неоднозначных соответствий (автоматическое объединение запрещено, нужен выбор пользователя).
 */
export const AMBIGUOUS_NAME_PAIRS = new Set<string>([
  pairKey("аренда", "аренда помещения"),
  pairKey("закупки", "закупка товаров"),
])

/**
 * Пары, которые нельзя объединять автоматически ни при каких условиях.
 */
export const FORBIDDEN_MATCH_PAIRS = new Set<string>([
  pairKey("логистика и доставка", "транспортные расходы"),
])

function toMatchDto(cat: ApiCategory): TemplateMatchCategoryDto {
  return {
    id: cat.id,
    system_code: cat.system_code ?? null,
    name: cat.name,
    description: cat.description ?? null,
    type: cat.type,
    is_system: cat.is_system,
    is_active: cat.is_active,
    project_id: cat.project_id ?? null,
  }
}

export function flattenTemplateCategories(template: IndustryProjectTemplate): ProjectTemplateCategory[] {
  return [
    ...template.categories.income,
    ...template.categories.expenses,
    ...template.categories.taxes,
  ]
}

export function mapApiTemplatesToUi(apiTemplates: ApiTemplateDto[]): IndustryProjectTemplate[] {
  if (!apiTemplates.length) return INDUSTRY_PROJECT_TEMPLATES
  const presetMeta = new Map(INDUSTRY_PROJECT_TEMPLATES.map((item) => [item.id, item]))
  return apiTemplates.map((tmpl) => {
    const code = tmpl.code as IndustryTemplateId
    const fallback = presetMeta.get(code)
    const buckets: IndustryProjectTemplate["categories"] = {
      income: [],
      expenses: [],
      taxes: [],
    }
    for (const cat of tmpl.categories) {
      const entry: ProjectTemplateCategory = {
        systemCode: cat.system_code || `sys_${cat.type.toLowerCase()}_${cat.id}`,
        name: cat.name,
        type: cat.type,
        description: cat.description ?? undefined,
      }
      if (cat.type === "INCOME") buckets.income.push(entry)
      else if (cat.type === "TAX") buckets.taxes.push(entry)
      else buckets.expenses.push(entry)
    }
    return {
      id: code,
      name: tmpl.name,
      shortDescription: tmpl.short_description || fallback?.shortDescription || "",
      applicationArea: tmpl.application_area || fallback?.applicationArea || "",
      defaultProjectPlaceholder: fallback?.defaultProjectPlaceholder || "Например, Новый проект",
      defaultDescriptionPlaceholder: fallback?.defaultDescriptionPlaceholder || "Краткое описание проекта",
      accentColor: fallback?.accentColor || "#245C9C",
      categories: buckets,
    }
  })
}

export function previewTemplateLocally(
  template: IndustryProjectTemplate,
  allCategories: ApiCategory[],
  attachedCategoryIds: Set<number> = new Set(),
  projectId = 0,
): TemplatePreviewResponse {
  const summary: TemplatePreviewSummary = {
    already_attached: 0,
    matched_system: 0,
    matched_user: 0,
    suggested_equivalent: 0,
    ambiguous: 0,
    will_create: 0,
  }

  const items: TemplateMatchItem[] = flattenTemplateCategories(template).map((seed) => {
    const targetNorm = normalizeCategoryName(seed.name)
    const sysCat =
      allCategories.find(
        (cat) => cat.is_system && seed.systemCode && cat.system_code === seed.systemCode,
      ) ??
      allCategories.find(
        (cat) =>
          cat.is_system &&
          cat.type === seed.type &&
          normalizeCategoryName(cat.name) === targetNorm,
      ) ??
      null

    const templateItem = {
      system_code: sysCat?.system_code ?? seed.systemCode ?? null,
      name: sysCat?.name ?? seed.name,
      type: seed.type,
      description: sysCat?.description ?? seed.description ?? null,
    }

    // 1. Уже подключена к проекту
    const already = allCategories.find(
      (cat) =>
        attachedCategoryIds.has(cat.id) &&
        cat.type === seed.type &&
        ((sysCat && cat.id === sysCat.id) || normalizeCategoryName(cat.name) === targetNorm),
    )
    if (already) {
      summary.already_attached += 1
      return {
        status: "already_attached",
        requires_user_choice: false,
        template_item: templateItem,
        matched_category: toMatchDto(already),
        system_category: sysCat ? toMatchDto(sysCat) : null,
        candidates: [],
      }
    }

    // 2. Анализ пользовательских статей того же типа
    const userCats = allCategories.filter((cat) => !cat.is_system && cat.type === seed.type)
    const exactUser: ApiCategory[] = []
    const equivalentUser: ApiCategory[] = []
    const ambiguousUser: ApiCategory[] = []

    for (const cat of userCats) {
      const catNorm = normalizeCategoryName(cat.name)
      const key = pairKey(seed.name, cat.name)
      if (FORBIDDEN_MATCH_PAIRS.has(key)) continue
      if (catNorm === targetNorm) exactUser.push(cat)
      else if (SUGGESTED_EQUIVALENT_PAIRS.has(key)) equivalentUser.push(cat)
      else if (AMBIGUOUS_NAME_PAIRS.has(key)) ambiguousUser.push(cat)
    }

    if (exactUser.length > 1) {
      summary.ambiguous += 1
      return {
        status: "ambiguous",
        requires_user_choice: true,
        template_item: templateItem,
        matched_category: null,
        system_category: sysCat ? toMatchDto(sysCat) : null,
        candidates: exactUser.map(toMatchDto),
      }
    }

    if (exactUser.length === 1) {
      summary.matched_user += 1
      return {
        status: "matched_user",
        requires_user_choice: false,
        template_item: templateItem,
        matched_category: toMatchDto(exactUser[0]),
        system_category: sysCat ? toMatchDto(sysCat) : null,
        candidates: [toMatchDto(exactUser[0])],
      }
    }

    if (ambiguousUser.length > 0) {
      summary.ambiguous += 1
      return {
        status: "ambiguous",
        requires_user_choice: true,
        template_item: templateItem,
        matched_category: null,
        system_category: sysCat ? toMatchDto(sysCat) : null,
        candidates: ambiguousUser.map(toMatchDto),
      }
    }

    if (equivalentUser.length > 0) {
      summary.suggested_equivalent += 1
      return {
        status: "suggested_equivalent",
        requires_user_choice: true,
        template_item: templateItem,
        matched_category: null,
        system_category: sysCat ? toMatchDto(sysCat) : null,
        candidates: equivalentUser.map(toMatchDto),
      }
    }

    if (sysCat) {
      summary.matched_system += 1
      return {
        status: "matched_system",
        requires_user_choice: false,
        template_item: templateItem,
        matched_category: toMatchDto(sysCat),
        system_category: toMatchDto(sysCat),
        candidates: [],
      }
    }

    summary.will_create += 1
    return {
      status: "will_create",
      requires_user_choice: false,
      template_item: templateItem,
      matched_category: null,
      system_category: null,
      candidates: [],
    }
  })

  return {
    template: { code: template.id, name: template.name },
    project_id: projectId,
    summary,
    items,
  }
}

export function buildResolvedSeeds(
  template: IndustryProjectTemplate,
  preview: TemplatePreviewResponse,
  resolutions: Record<string, TemplateResolution> = {},
): ApiCategorySeed[] {
  const result: ApiCategorySeed[] = []
  const byCode = new Map(
    preview.items.map((item) => [
      item.template_item.system_code || normalizeCategoryName(item.template_item.name),
      item,
    ]),
  )

  for (const seed of flattenTemplateCategories(template)) {
    const key = seed.systemCode || normalizeCategoryName(seed.name)
    const match = byCode.get(key)
    const resolution =
      resolutions[seed.systemCode] ??
      resolutions[normalizeCategoryName(seed.name)] ??
      null

    if (resolution?.action === "skip" || resolution?.action === "use_existing") {
      continue
    }
    if (match?.status === "already_attached") {
      continue
    }
    result.push({
      name: seed.name,
      type: seed.type,
      system_code: seed.systemCode,
    })
  }
  return result
}
