export type IndustryTemplateId = "pvz" | "marketplace_seller" | "universal_business"

export type ProjectCategoryType = "INCOME" | "EXPENSE" | "TAX"

export type ProjectCategoryTab = "expenses" | "income" | "taxes"

export interface ProjectTemplateCategory {
  systemCode: string
  name: string
  type: ProjectCategoryType
  description?: string
}

export interface IndustryProjectTemplate {
  id: IndustryTemplateId
  name: string
  shortDescription: string
  applicationArea: string
  defaultProjectPlaceholder: string
  defaultDescriptionPlaceholder: string
  accentColor: string
  categories: {
    income: ProjectTemplateCategory[]
    expenses: ProjectTemplateCategory[]
    taxes: ProjectTemplateCategory[]
  }
}

export interface ProjectCategoryItem {
  id: string
  systemCode?: string | null
  name: string
  description?: string | null
  type?: ProjectCategoryType
  system: boolean
  active: boolean
}

export type ProjectCategoryBuckets = Record<ProjectCategoryTab, ProjectCategoryItem[]>

export type TemplateMatchStatus =
  | "already_attached"
  | "matched_system"
  | "matched_user"
  | "suggested_equivalent"
  | "ambiguous"
  | "will_create"

export type TemplateResolutionAction = "use_existing" | "use_system" | "skip"

export interface TemplateResolution {
  action: TemplateResolutionAction
  category_id?: number
}

export interface TemplateMatchCategoryDto {
  id: number
  system_code?: string | null
  name: string
  description?: string | null
  type: ProjectCategoryType
  is_system: boolean
  is_active: boolean
  project_id?: number | null
}

export interface TemplateMatchItem {
  status: TemplateMatchStatus
  requires_user_choice: boolean
  template_item: {
    system_code: string | null
    name: string
    type: ProjectCategoryType
    description?: string | null
  }
  matched_category: TemplateMatchCategoryDto | null
  system_category: TemplateMatchCategoryDto | null
  candidates: TemplateMatchCategoryDto[]
}

export interface TemplatePreviewSummary {
  already_attached: number
  matched_system: number
  matched_user: number
  suggested_equivalent: number
  ambiguous: number
  will_create: number
}

export interface TemplatePreviewResponse {
  template: {
    id?: number
    code: string
    name: string
  }
  project_id: number
  summary: TemplatePreviewSummary
  items: TemplateMatchItem[]
}

export interface TemplateApplyResponse {
  template: {
    id?: number
    code: string
    name: string
  }
  project_id: number
  attached: TemplateMatchCategoryDto[]
  reused: TemplateMatchCategoryDto[]
  already_attached: TemplateMatchCategoryDto[]
  pending_choices: TemplateMatchItem[]
  skipped: Array<{ system_code: string | null; name: string; type: ProjectCategoryType }>
}

export interface CategoryMergeResponse {
  source_category_id: number
  target_category_id: number
  moved_transactions: number
  source_deleted: boolean
}

export function buildProjectCategoriesFromTemplate(
  projectId: string,
  template: IndustryProjectTemplate,
): ProjectCategoryBuckets {
  return {
    income: template.categories.income.map((item) => ({
      id: `${projectId}-${template.id}-${item.systemCode}`,
      systemCode: item.systemCode,
      name: item.name,
      description: item.description,
      type: item.type,
      system: true,
      active: true,
    })),
    expenses: template.categories.expenses.map((item) => ({
      id: `${projectId}-${template.id}-${item.systemCode}`,
      systemCode: item.systemCode,
      name: item.name,
      description: item.description,
      type: item.type,
      system: true,
      active: true,
    })),
    taxes: template.categories.taxes.map((item) => ({
      id: `${projectId}-${template.id}-${item.systemCode}`,
      systemCode: item.systemCode,
      name: item.name,
      description: item.description,
      type: item.type,
      system: true,
      active: true,
    })),
  }
}

export function buildEmptyProjectCategories(): ProjectCategoryBuckets {
  return {
    expenses: [],
    income: [],
    taxes: [],
  }
}

export function countProjectCategories(categories?: ProjectCategoryBuckets): number {
  if (!categories) return 0
  return categories.income.length + categories.expenses.length + categories.taxes.length
}
