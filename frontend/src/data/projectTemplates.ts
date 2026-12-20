import type { IndustryProjectTemplate } from "../types/templates"

export const INDUSTRY_PROJECT_TEMPLATES: IndustryProjectTemplate[] = [
  {
    id: "pvz",
    name: "Пункт выдачи заказов (ПВЗ)",
    shortDescription:
      "Готовый набор статей для пунктов выдачи Wildberries, Ozon, Яндекс Маркет и СДЭК.",
    applicationArea: "Пункты выдачи заказов и офлайн-точки обслуживания клиентов",
    defaultProjectPlaceholder: "Например, ПВЗ Wildberries на Ленина",
    defaultDescriptionPlaceholder: "Например, пункт выдачи заказов",
    accentColor: "#2563EB",
    categories: {
      income: [
        {
          systemCode: "sys_inc_marketplace_fee",
          name: "Вознаграждение от маркетплейса",
          type: "INCOME",
          description: "Агентское вознаграждение и выплаты за работу ПВЗ",
        },
        {
          systemCode: "sys_inc_extra_services",
          name: "Дополнительные услуги",
          type: "INCOME",
          description: "Дополнительные услуги для клиентов и партнёров",
        },
        {
          systemCode: "sys_inc_other",
          name: "Прочие доходы",
          type: "INCOME",
          description: "Прочие доходы направления",
        },
      ],
      expenses: [
        {
          systemCode: "sys_exp_premises_rent",
          name: "Аренда помещения",
          type: "EXPENSE",
          description: "Аренда помещения ПВЗ или торговой точки",
        },
        {
          systemCode: "sys_exp_utilities",
          name: "Коммунальные услуги",
          type: "EXPENSE",
          description: "Коммунальные платежи (электроэнергия, вода, отопление)",
        },
        {
          systemCode: "sys_exp_internet_telecom",
          name: "Интернет и связь",
          type: "EXPENSE",
          description: "Расходы на интернет, телефонию и связь",
        },
        {
          systemCode: "sys_exp_salary",
          name: "Заработная плата",
          type: "EXPENSE",
          description: "Выплата заработной платы сотрудникам",
        },
        {
          systemCode: "sys_exp_household",
          name: "Хозяйственные товары",
          type: "EXPENSE",
          description: "Закупка хозяйственных товаров и инвентаря",
        },
        {
          systemCode: "sys_exp_consumables",
          name: "Расходные материалы",
          type: "EXPENSE",
          description: "Расходные материалы для операционной деятельности",
        },
        {
          systemCode: "sys_exp_maintenance",
          name: "Ремонт и обслуживание",
          type: "EXPENSE",
          description: "Ремонт и техническое обслуживание оборудования и помещений",
        },
        {
          systemCode: "sys_exp_other",
          name: "Прочие расходы",
          type: "EXPENSE",
          description: "Прочие операционные расходы",
        },
      ],
      taxes: [
        {
          systemCode: "sys_tax_payments",
          name: "Налоговые платежи",
          type: "TAX",
          description: "Основные налоговые платежи",
        },
        {
          systemCode: "sys_tax_insurance",
          name: "Страховые взносы",
          type: "TAX",
          description: "Обязательные страховые взносы",
        },
        {
          systemCode: "sys_tax_other",
          name: "Прочие налоговые платежи",
          type: "TAX",
          description: "Прочие налоги, сборы и пошлины",
        },
      ],
    },
  },
  {
    id: "marketplace_seller",
    name: "Продажа товаров на маркетплейсах",
    shortDescription:
      "Учёт закупок, комиссий площадок, логистики, хранения, упаковки и рекламного продвижения.",
    applicationArea: "Селлеры и онлайн-магазины на Wildberries, Ozon, Яндекс Маркет",
    defaultProjectPlaceholder: "Например, Магазин товаров на Ozon",
    defaultDescriptionPlaceholder: "Например, продажи на маркетплейсе",
    accentColor: "#10B981",
    categories: {
      income: [
        {
          systemCode: "sys_inc_goods_sales",
          name: "Продажа товаров",
          type: "INCOME",
          description: "Выручка от реализации товаров",
        },
        {
          systemCode: "sys_inc_returns_adj",
          name: "Возвраты и корректировки",
          type: "INCOME",
          description: "Компенсации и корректировки выплат от площадок",
        },
        {
          systemCode: "sys_inc_other",
          name: "Прочие доходы",
          type: "INCOME",
          description: "Прочие доходы направления",
        },
      ],
      expenses: [
        {
          systemCode: "sys_exp_goods_purchase",
          name: "Закупка товаров",
          type: "EXPENSE",
          description: "Закупка товаров для последующей перепродажи",
        },
        {
          systemCode: "sys_exp_marketplace_commission",
          name: "Комиссия маркетплейса",
          type: "EXPENSE",
          description: "Комиссии торговых площадок и маркетплейсов",
        },
        {
          systemCode: "sys_exp_logistics_delivery",
          name: "Логистика и доставка",
          type: "EXPENSE",
          description: "Расходы на логистику и доставку товаров",
        },
        {
          systemCode: "sys_exp_storage",
          name: "Хранение товаров",
          type: "EXPENSE",
          description: "Складское хранение товаров",
        },
        {
          systemCode: "sys_exp_packaging_consumables",
          name: "Упаковка и расходные материалы",
          type: "EXPENSE",
          description: "Упаковочные и расходные материалы для отгрузки",
        },
        {
          systemCode: "sys_exp_ads_promo",
          name: "Реклама и продвижение",
          type: "EXPENSE",
          description: "Расходы на рекламу и продвижение на площадках",
        },
        {
          systemCode: "sys_exp_returns_losses",
          name: "Возвраты и потери",
          type: "EXPENSE",
          description: "Убытки от возвратов, порчи и недостач",
        },
        {
          systemCode: "sys_exp_other",
          name: "Прочие расходы",
          type: "EXPENSE",
          description: "Прочие операционные расходы",
        },
      ],
      taxes: [
        {
          systemCode: "sys_tax_payments",
          name: "Налоговые платежи",
          type: "TAX",
          description: "Основные налоговые платежи",
        },
        {
          systemCode: "sys_tax_insurance",
          name: "Страховые взносы",
          type: "TAX",
          description: "Обязательные страховые взносы",
        },
        {
          systemCode: "sys_tax_other",
          name: "Прочие налоговые платежи",
          type: "TAX",
          description: "Прочие налоги, сборы и пошлины",
        },
      ],
    },
  },
  {
    id: "universal_business",
    name: "Универсальный бизнес",
    shortDescription:
      "Базовый сбалансированный набор статей доходов, расходов и налогов для большинства видов деятельности.",
    applicationArea: "Розничная торговля, услуги, агентства и смешанный малый бизнес",
    defaultProjectPlaceholder: "Например, Основной бизнес",
    defaultDescriptionPlaceholder: "Например, продажи и услуги",
    accentColor: "#6366F1",
    categories: {
      income: [
        {
          systemCode: "sys_inc_goods_sales",
          name: "Продажа товаров",
          type: "INCOME",
          description: "Выручка от реализации товаров",
        },
        {
          systemCode: "sys_inc_services",
          name: "Оказание услуг",
          type: "INCOME",
          description: "Доходы от оказания услуг и выполнения работ",
        },
        {
          systemCode: "sys_inc_other",
          name: "Прочие доходы",
          type: "INCOME",
          description: "Прочие доходы направления",
        },
      ],
      expenses: [
        {
          systemCode: "sys_exp_rent",
          name: "Аренда",
          type: "EXPENSE",
          description: "Общие расходы на аренду",
        },
        {
          systemCode: "sys_exp_utilities",
          name: "Коммунальные услуги",
          type: "EXPENSE",
          description: "Коммунальные платежи (электроэнергия, вода, отопление)",
        },
        {
          systemCode: "sys_exp_internet_telecom",
          name: "Интернет и связь",
          type: "EXPENSE",
          description: "Расходы на интернет, телефонию и связь",
        },
        {
          systemCode: "sys_exp_purchases",
          name: "Закупки",
          type: "EXPENSE",
          description: "Общие закупки для ведения деятельности",
        },
        {
          systemCode: "sys_exp_salary",
          name: "Заработная плата",
          type: "EXPENSE",
          description: "Выплата заработной платы сотрудникам",
        },
        {
          systemCode: "sys_exp_ads",
          name: "Реклама",
          type: "EXPENSE",
          description: "Общие расходы на рекламу и маркетинг",
        },
        {
          systemCode: "sys_exp_transport",
          name: "Транспортные расходы",
          type: "EXPENSE",
          description: "Транспортные и путевые расходы",
        },
        {
          systemCode: "sys_exp_other",
          name: "Прочие расходы",
          type: "EXPENSE",
          description: "Прочие операционные расходы",
        },
      ],
      taxes: [
        {
          systemCode: "sys_tax_payments",
          name: "Налоговые платежи",
          type: "TAX",
          description: "Основные налоговые платежи",
        },
        {
          systemCode: "sys_tax_insurance",
          name: "Страховые взносы",
          type: "TAX",
          description: "Обязательные страховые взносы",
        },
        {
          systemCode: "sys_tax_other",
          name: "Прочие налоговые платежи",
          type: "TAX",
          description: "Прочие налоги, сборы и пошлины",
        },
      ],
    },
  },
]
