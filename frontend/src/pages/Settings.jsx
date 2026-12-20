
import { Link } from 'react-router-dom'

import {
  UserRound,
  Mail,
  SlidersHorizontal,
  LayoutGrid,
  Sparkles,
  RotateCcw,
  Info,
  ChevronRight,
  Plane
} from 'lucide-react'

import './Settings.css'

function Settings({
  profile,
  preferences,
  onChangePreferences
}) {
  function changeSetting(key, value) {
    onChangePreferences(prev => ({
      ...prev,
      [key]: value
    }))
  }

  function resetSettings() {
    onChangePreferences({
      compact: false,
      reduceMotion: false
    })
  }

  return (
    <div className="settings-page">

      <div className="page-header">
        <div>
          <h1>Настройки</h1>
          <p>Персонализируй свой TravelBook</p>
        </div>
      </div>

      {/* Аккаунт */}

      <section className="settings-section">

        <div className="settings-heading">
          <UserRound size={24} />
          <h2>Аккаунт</h2>
        </div>

        {profile ? (
          <>
            <div className="settings-row">

              <div className="settings-row-icon">
                <UserRound size={22} />
              </div>

              <div className="settings-row-info">
                <strong>Имя пользователя</strong>
                <span>{profile.display_name}</span>
              </div>

            </div>

            <div className="settings-row">

              <div className="settings-row-icon">
                <Mail size={22} />
              </div>

              <div className="settings-row-info">
                <strong>Электронная почта</strong>
                <span>{profile.email}</span>
              </div>

            </div>

            <div className="settings-row">
              <div className="settings-row-info">
                <strong>ID пользователя</strong>
                <span>
                  {profile.id}
                  {' — '}
                  можно использовать для приглашений
                </span>
              </div>
            </div>

            <Link
              to="/profile"
              className="settings-profile-link"
            >
              Перейти в профиль
              <ChevronRight size={18} />
            </Link>
          </>
        ) : (
          <Link
            to="/login"
            className="primary-button"
          >
            Войти в аккаунт
          </Link>
        )}

      </section>

      {/* Внешний вид */}

      <section className="settings-section">

        <div className="settings-heading">
          <SlidersHorizontal size={24} />
          <h2>Внешний вид</h2>
        </div>

        <div className="settings-row">

          <div className="settings-row-icon">
            <LayoutGrid size={22} />
          </div>

          <div className="settings-row-info">
            <strong>Компактный режим</strong>
            <span>
              Уменьшить отступы на страницах
            </span>
          </div>

          <label className="settings-switch">
            <input
              type="checkbox"
              aria-label="Компактный режим"
              checked={preferences.compact}
              onChange={event =>
                changeSetting(
                  'compact',
                  event.target.checked
                )
              }
            />
            <span />
          </label>

        </div>

        <div className="settings-row">

          <div className="settings-row-icon">
            <Sparkles size={22} />
          </div>

          <div className="settings-row-info">
            <strong>Уменьшение анимации</strong>
            <span>
              Отключить декоративные эффекты карточек
            </span>
          </div>

          <label className="settings-switch">
            <input
              type="checkbox"
              aria-label="Уменьшение анимации"
              checked={preferences.reduceMotion}
              onChange={event =>
                changeSetting(
                  'reduceMotion',
                  event.target.checked
                )
              }
            />
            <span />
          </label>

        </div>

        <button
          type="button"
          className="settings-reset"
          onClick={resetSettings}
        >
          <RotateCcw size={17} />
          Сбросить настройки
        </button>

        <p className="settings-note">
          Настройки автоматически сохраняются
          в этом браузере.
        </p>

      </section>

      {/* О приложении */}

      <section className="settings-section">

        <div className="settings-heading">
          <Info size={24} />
          <h2>О приложении</h2>
        </div>

        <div className="settings-about">

          <div className="settings-about-icon">
            <Plane size={32} />
          </div>

          <div>
            <h3>TravelBook</h3>

            <p>
              Планируй путешествия, открывай новые
              места и сохраняй яркие воспоминания.
            </p>

            <span>2026</span>
          </div>

        </div>

      </section>

    </div>
  )
}

export default Settings
