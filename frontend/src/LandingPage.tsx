import type { ReactNode } from "react"
import heroShot from "./assets/landing/hero.jpg"
import reportShot from "./assets/landing/report.jpg"
import entryShot from "./assets/landing/entry.jpg"
import filtersShot from "./assets/landing/filters.jpg"
import dashboardShot from "./assets/landing/dashboard.jpg"

type LandingScreen = "home" | "login" | "register"

function ArrowIcon() {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M5 12h14M14 7l5 5-5 5" />
    </svg>
  )
}

export default function LandingPage({
  onNavigate,
  logo,
}: {
  onNavigate: (screen: LandingScreen) => void
  logo: ReactNode
}) {
  return (
    <main className="home home--landing">
      <div className="home__glow home__glow--one" />
      <div className="home__glow home__glow--two" />

      {/* NAV */}
      <header className="nav shell">
        <div className="nav__brand">{logo}</div>
        <nav className="nav__actions" aria-label="Действия">
          <button
            type="button"
            className="button button--ghost"
            onClick={() => onNavigate("login")}
          >
            Войти
          </button>
          <button
            type="button"
            className="button button--primary"
            onClick={() => onNavigate("register")}
          >
            Попробовать бесплатно
          </button>
        </nav>
      </header>

      {/* HERO */}
      <section className="hero shell" id="top">
        <div className="hero__copy">
          <p className="eyebrow">Раздельный учёт по проектам</p>
          <h1>
            Какой из твоих проектов приносит деньги, а{"\u00A0"}какой их{"\u00A0"}
            <span>съедает?</span>
          </h1>
          <p className="hero__text">
            Bifintra считает чистую прибыль по каждому направлению — в рублях и в процентах.
            Хватит смешивать деньги разных дел в один котёл и принимать решения вслепую.
          </p>
          <div className="hero__cta">
            <button
              type="button"
              className="button button--primary button--large"
              onClick={() => onNavigate("register")}
            >
              <span>Попробовать бесплатно</span>
              <ArrowIcon />
            </button>
          </div>
          <p className="hero__note">
            Бесплатно · работает в браузере и на телефоне · регистрация — минута
          </p>
        </div>
        <div className="hero__art">
          <img
            className="hero__shot"
            src={heroShot}
            alt="Дашборд Bifintra: динамика доходов и расходов по месяцам и чистая прибыль по каждому проекту — ПВЗ ДружБа +66 546 ₽, Вторая жизнь книг +30 247 ₽"
          />
        </div>
      </section>

      {/* PROBLEM */}
      <section className="section shell">
        <div className="section-heading">
          <p className="eyebrow">Знакомо?</p>
          <h2>Выручка есть, а понимания, где прибыль — нет</h2>
          <p>
            Когда дел несколько, деньги идут в общий котёл. Ты видишь оборот, но не видишь,
            какое направление кормит бизнес, а какое тихо его съедает.
          </p>
        </div>
        <div className="grid3">
          <div className="benefit">
            <div className="benefit__icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M3 7h18M3 12h18M3 17h18" />
              </svg>
            </div>
            <h3>Всё на одном счёте</h3>
            <p>
              Доходы и расходы разных дел сливаются — непонятно, сколько приносит каждое
              направление по отдельности.
            </p>
          </div>
          <div className="benefit">
            <div className="benefit__icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M3 17l6-6 4 4 8-8" />
                <path d="M21 7v5h-5" />
              </svg>
            </div>
            <h3>Деньги есть, прибыли нет</h3>
            <p>
              Продажи растут, а в конце месяца денег на счёте нет. Скрытые расходы съедают
              маржу — а ты этого не видишь.
            </p>
          </div>
          <div className="benefit">
            <div className="benefit__icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 9v4M12 17h.01" />
                <path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
              </svg>
            </div>
            <h3>Решения вслепую</h3>
            <p>
              Развиваешь убыточное направление, потому что нет цифр, на которые можно опереться.
            </p>
          </div>
        </div>
      </section>

      {/* SHOWCASE / WOW */}
      <section className="section shell">
        <div className="showcase">
          <div>
            <p className="eyebrow">Как это выглядит</p>
            <h2 className="showcase__title">
              Открой дашборд — сразу видно: это растить, это закрывать
            </h2>
            <ul className="showcase__list">
              <li>
                <b>Раздельно по каждому проекту.</b> Никакого смешивания — прибыль каждого
                направления отдельно.
              </li>
              <li>
                <b>Прибыль в ₽ и в %.</b> Проценты от выручки показывают, что ест маржу, и
                позволяют сравнить проекты разного масштаба.
              </li>
              <li>
                <b>Сравнение периодов и проектов.</b> Месяц к месяцу, проект к проекту — динамика
                на одном экране.
              </li>
            </ul>
            <button
              type="button"
              className="button button--primary button--large showcase__cta"
              onClick={() => onNavigate("register")}
            >
              <span>Посмотреть на своих данных</span>
              <ArrowIcon />
            </button>
          </div>
          <figure className="shotwrap">
            <img
              className="shot"
              src={reportShot}
              alt="Финансовый отчёт по категориям в Bifintra: доходы и расходы разбиты по статьям — вознаграждение от маркетплейса, аренда, заработная плата и другие"
            />
            <figcaption className="shotcap">
              Отчёт по категориям — видно, куда уходят деньги и что съедает маржу
            </figcaption>
          </figure>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section className="section shell">
        <div className="section-heading">
          <p className="eyebrow">Как это работает</p>
          <h2>Три шага до понятной картины</h2>
        </div>
        <div className="steps">
          <div className="step">
            <span className="step__num">1</span>
            <h3>Занеси операции</h3>
            <p>
              Занеси вручную за секунды или прими выписку из банка. Дата, сумма, проект и
              категория — и операция в учёте.
            </p>
            <img
              className="shot"
              src={entryShot}
              alt="Форма добавления операции: сумма, дата факта и начисления, проект и категория"
            />
          </div>
          <div className="step">
            <span className="step__num">2</span>
            <h3>Выбери проект и формат</h3>
            <p>
              Фильтр по проектам, метод учёта (кассовый или начисления) и переключатель ₽ / % —
              смотришь именно то, что нужно.
            </p>
            <img
              className="shot"
              src={filtersShot}
              alt="Фильтры отчёта: период, выбор проектов, метод учёта и вид отчёта — суммы или проценты"
            />
          </div>
          <div className="step">
            <span className="step__num">3</span>
            <h3>Увидь прибыль и структуру</h3>
            <p>
              Чистая прибыль за период и разбивка доходов и расходов по категориям — видно, что
              съедает маржу.
            </p>
            <img
              className="shot"
              src={dashboardShot}
              alt="Показатели доходы, расходы, налоги, чистая прибыль и структура по категориям"
            />
          </div>
        </div>
      </section>

      {/* WHY US */}
      <section className="section shell">
        <div className="section-heading">
          <p className="eyebrow">Почему Bifintra</p>
          <h2>Не таблица, не банк и не бухгалтерия</h2>
          <p>
            Мы сделали инструмент ровно под ту задачу, ради которой самозанятые и предприниматели
            вообще считают деньги — понять прибыльность своих дел.
          </p>
        </div>
        <div className="grid3">
          <div className="benefit">
            <div className="benefit__icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M4 4h16v16H4z" />
                <path d="M4 10h16M10 4v16" />
              </svg>
            </div>
            <h3>Вместо Excel</h3>
            <p>
              Готовая прибыль по проектам без формул, сводных таблиц и ошибок ручного ввода. Внёс
              суммы — получил отчёт.
            </p>
          </div>
          <div className="benefit">
            <div className="benefit__icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M3 21h18M5 21V10l7-5 7 5v11" />
                <path d="M9 21v-6h6v6" />
              </svg>
            </div>
            <h3>Вместо банковского приложения</h3>
            <p>
              Загружай выручку с нескольких счетов и заводи наличку, разделяй деньги по проектам.
            </p>
          </div>
          <div className="benefit">
            <div className="benefit__icon">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M9 11l3 3 8-8" />
                <path d="M20 12v6a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h9" />
              </svg>
            </div>
            <h3>Вместо бухгалтерии</h3>
            <p>
              Не нужны накладные, акты и счёт-фактуры. Только твои реальные доходы и расходы —
              понятно за 5 минут.
            </p>
          </div>
        </div>
      </section>

      {/* FINAL CTA */}
      <section className="section shell" id="register">
        <div className="cta">
          <div>
            <p className="eyebrow">Начните сегодня</p>
            <h2>Узнай, какой проект убыточный — сегодня</h2>
            <p>
              Зарегистрируйся бесплатно и посчитай прибыль своих направлений за 15 минут. Без
              карты, без документов, без настройки.
            </p>
          </div>
          <button
            type="button"
            className="button button--white button--large"
            onClick={() => onNavigate("register")}
          >
            <span>Попробовать бесплатно</span>
            <ArrowIcon />
          </button>
        </div>
      </section>

      {/* FOOTER */}
      <footer className="footer shell">
        <div className="fbrand">
          <div>{logo}</div>
          <p>
            Раздельный учёт финансов по проектам. Анализируй прибыль каждого направления и решай,
            что растить, а что закрывать.
          </p>
        </div>
        <nav aria-label="Разделы">
          <button type="button" onClick={(e) => e.preventDefault()}>
            Политика конфиденциальности
          </button>
        </nav>
        <div className="copy">bifintra.ru</div>
      </footer>
    </main>
  )
}
