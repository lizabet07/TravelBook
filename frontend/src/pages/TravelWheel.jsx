
import { useState, useEffect } from 'react'

import {
  Compass,
  MapPin,
  Shuffle,
  Sparkles,
  RefreshCw
} from 'lucide-react'

import { getCountries, getCities } from '../api/catalog'
import { request, API_URL } from '../api/client'

import './TravelWheel.css'

const colors = [
  '#66855d',
  '#e4ebdd',
  '#a7b99a',
  '#eee5d4'
]

// Случайная подборка стран

function selectCountries(items) {
  const shuffled = [...items]

  for (let i = shuffled.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))

    ;[shuffled[i], shuffled[j]] =
      [shuffled[j], shuffled[i]]
  }

  return shuffled.slice(0, 8)
}

// Фотография страны

function CountryPhoto({ photo, name }) {
  const [failed, setFailed] = useState(false)

  if (!photo?.content_url || failed) {
    return (
      <div className="wheel-photo-placeholder">
        <Compass size={65} />
      </div>
    )
  }

  return (
    <>
      <img
        className="wheel-country-photo"
        src={
          `${API_URL.replace(/\/$/, '')}/` +
          photo.content_url.replace(/^\//, '')
        }
        alt={name}
        onError={() => setFailed(true)}
      />

      <div className="wheel-photo-credit">
        Фото: {photo.author}

        {photo.credit && (
          <> · {photo.credit}</>
        )}

        {' · '}

        <a
          href={photo.license_url}
          target="_blank"
          rel="noopener noreferrer"
        >
          {photo.license_code}
        </a>

        {' · '}

        <a
          href={photo.source_url}
          target="_blank"
          rel="noopener noreferrer"
        >
          Источник
        </a>
      </div>
    </>
  )
}

function TravelWheel({ token }) {
  const [availableCountries, setAvailableCountries] = useState([])
  const [countries, setCountries] = useState([])
  const [cities, setCities] = useState([])

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)

  const [rotation, setRotation] = useState(0)
  const [spinning, setSpinning] = useState(false)
  const [selectedIndex, setSelectedIndex] = useState(null)
  const [result, setResult] = useState(null)

  const sectorAngle = countries.length
    ? 360 / countries.length
    : 0

  // Загружаем страны из Backend

  useEffect(() => {
    let active = true

    async function loadCountries() {
      setLoading(true)
      setError('')
      setResult(null)
      setSpinning(false)
      setSelectedIndex(null)
      setRotation(0)

      try {
        const [countryData, cityData, mapData] =
          await Promise.all([
            getCountries(),

            getCities(),

            token
              ? request('/users/me/map', { token })
              : Promise.resolve({ countries: [] })
          ])

        if (!active) return

        // Определяем уже посещённые страны

        const visitedIds = new Set(
          (mapData.countries || [])
            .filter(country =>
              country.statuses.includes('visited')
            )
            .map(country => String(country.id))
        )

        // Исключаем посещённые страны

        const available = countryData.filter(
          country => !visitedIds.has(String(country.id))
        )

        setAvailableCountries(available)
        setCountries(selectCountries(available))
        setCities(cityData)

      } catch (err) {
        if (active) {
          setCountries([])
          setAvailableCountries([])

          setError(
            err.message ||
            'Не удалось загрузить страны'
          )
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadCountries()

    return () => {
      active = false
    }
  }, [token, reload])

  // Обновление подборки

  function shuffleCountries() {
    if (spinning || loading) return

    setCountries(selectCountries(availableCountries))
    setRotation(0)
    setSelectedIndex(null)
    setResult(null)
  }

  // Вращение колеса

  function spinWheel() {
    if (spinning || loading || !countries.length) {
      return
    }

    const index = Math.floor(
      Math.random() * countries.length
    )

    const targetAngle =
      (360 - index * sectorAngle) % 360

    const currentAngle = rotation % 360

    const extraAngle =
      (targetAngle - currentAngle + 360) % 360

    setSelectedIndex(index)
    setResult(null)
    setSpinning(true)

    setRotation(
      rotation + 360 * 5 + extraAngle
    )
  }

  function finishSpin(event) {
    if (
      event.target !== event.currentTarget ||
      event.propertyName !== 'transform' ||
      !spinning
    ) return

    setResult(countries[selectedIndex])
    setSpinning(false)
  }

  // Запасное завершение вращения,
  // если браузер не вызвал transitionend

  useEffect(() => {
    if (!spinning || selectedIndex === null) {
      return
    }

    const timer = window.setTimeout(() => {
      setResult(countries[selectedIndex])
      setSpinning(false)
    }, 4500)

    return () => {
      window.clearTimeout(timer)
    }
  }, [spinning, selectedIndex, countries])

  const resultCity = result
    ? cities.find(city =>
        String(city.country_id) === String(result.id)
      )
    : null

  const resultPhoto =
    result?.photo || resultCity?.photo

  return (
    <div className="travel-wheel-page">

      <div className="page-header">
        <div>
          <h1>Колесо путешествий</h1>
          <p>
            Позволь случаю выбрать твоё следующее приключение.
          </p>
        </div>
      </div>

      <div className="wheel-layout">

        <section className="wheel-panel">

          <div className="wheel-heading">
            <Compass size={27} />
            <h2>Куда отправимся?</h2>
            <p>Крути колесо и открывай новые страны</p>
          </div>

          {loading ? (
            <div className="wheel-empty">
              <Compass size={45} />
              <p>Загружаем страны...</p>
            </div>
          ) : error ? (
            <div className="wheel-empty">
              <Compass size={45} />

              <h2>Не удалось загрузить страны</h2>

              <p>{error}</p>

              <button
                className="wheel-again-button"
                onClick={() =>
                  setReload(prev => prev + 1)
                }
              >
                Повторить
              </button>
            </div>
          ) : countries.length === 0 ? (
            <div className="wheel-empty">
              <Compass size={45} />

              <h2>Нет новых направлений</h2>

              <p>
                В каталоге не осталось
                непосещённых стран.
              </p>

              <button
                className="wheel-again-button"
                onClick={() =>
                  setReload(prev => prev + 1)
                }
              >
                Обновить
              </button>
            </div>
          ) : (
            <>

              <div className="wheel-wrapper">

                <div className="wheel-pointer" />

                <div
                  key={countries.map(country => country.id).join('-')}
                  className="wheel-disc"
                  style={{
                    transform: `rotate(${rotation}deg)`
                  }}
                  onTransitionEnd={finishSpin}
                >

                  <svg viewBox="0 0 400 400">

                    {countries.map((country, index) => {

                      const start =
                        (index * sectorAngle - 90 - sectorAngle / 2)
                        * Math.PI / 180

                      const end =
                        (index * sectorAngle - 90 + sectorAngle / 2)
                        * Math.PI / 180

                      const middle =
                        (index * sectorAngle - 90)
                        * Math.PI / 180

                      const x1 = 200 + 190 * Math.cos(start)
                      const y1 = 200 + 190 * Math.sin(start)

                      const x2 = 200 + 190 * Math.cos(end)
                      const y2 = 200 + 190 * Math.sin(end)

                      const textX = 200 + 130 * Math.cos(middle)
                      const textY = 200 + 130 * Math.sin(middle)

                      const shortName =
                        country.name.length > 16
                          ? country.name.slice(0, 14) + '…'
                          : country.name

                      return (
                        <g key={country.id}>

                          <title>{country.name}</title>

                          {countries.length === 1 ? (
                            <circle
                              cx="200"
                              cy="200"
                              r="190"
                              fill={colors[0]}
                              stroke="white"
                              strokeWidth="3"
                            />
                          ) : (
                            <path
                              d={`
                                M 200 200
                                L ${x1} ${y1}
                                A 190 190 0 0 1 ${x2} ${y2}
                                Z
                              `}
                              fill={colors[index % colors.length]}
                              stroke="white"
                              strokeWidth="3"
                            />
                          )}

                          <text
                            x={textX}
                            y={textY}
                            textAnchor="middle"
                            dominantBaseline="middle"
                            fontSize={
                              country.name.length > 12
                                ? 11
                                : 14
                            }
                            fontWeight="700"
                            fill={
                              index % 4 === 0
                                ? '#ffffff'
                                : '#344c36'
                            }
                            transform={`
                              rotate(
                                ${index * sectorAngle},
                                ${textX},
                                ${textY}
                              )
                            `}
                          >
                            {shortName}
                          </text>

                        </g>
                      )
                    })}

                  </svg>
                </div>

                <div className="wheel-center">
                  <Compass size={35} />
                </div>

              </div>

              <button
                className="wheel-spin-button"
                onClick={spinWheel}
                disabled={spinning}
              >
                <Shuffle size={20} />

                {spinning
                  ? 'Выбираем направление...'
                  : 'Крутить колесо'}

              </button>

              <button
                className="wheel-shuffle-button"
                onClick={shuffleCountries}
                disabled={spinning}
              >
                <RefreshCw size={17} />
                Обновить подборку стран
              </button>

              <p className="wheel-note">
                {countries.length} направлений из{' '}
                {availableCountries.length} доступных
              </p>

              {token && (
                <p className="wheel-filter-note">
                  Уже посещённые страны исключены
                </p>
              )}

            </>
          )}

        </section>

        <section
          className="wheel-result"
          aria-live="polite"
        >

          {result ? (
            <div className="wheel-result-content">

              <CountryPhoto
                key={result.id}
                photo={resultPhoto}
                name={resultPhoto === result?.photo
                  ? result.name
                  : resultCity?.name || result.name}
              />

              <span className="wheel-result-label">
                <Sparkles size={16} />
                Твоё следующее направление
              </span>

              <h2>{result.name}</h2>

              {resultCity && (
                <div className="wheel-city">
                  <MapPin size={18} />
                  {resultCity.name}
                </div>
              )}

              <p>
                {result.description ||
                  'Открой для себя новое направление и запланируй незабываемое путешествие.'}
              </p>

              <button
                className="wheel-again-button"
                onClick={spinWheel}
                disabled={spinning}
              >
                Попробовать ещё раз
              </button>

            </div>
          ) : (
            <div className="wheel-empty">

              <div className="wheel-empty-icon">
                <Compass size={48} />
              </div>

              <h2>
                {spinning
                  ? 'Выбираем направление...'
                  : 'Твоё приключение ждёт'}
              </h2>

              <p>
                Крути колесо, чтобы открыть новую страну.
              </p>

            </div>
          )}

        </section>

      </div>
    </div>
  )
}

export default TravelWheel
