
import { useState } from 'react'
import { Compass, MapPin, Shuffle, Sparkles } from 'lucide-react'
import './TravelWheel.css'


const countries = [
  {
    name: 'Италия',
    city: 'Рим',
    description: 'Старинная архитектура, уютные улочки и итальянская кухня.',
    image: 'https://images.unsplash.com/photo-1552832230-c0197dd311b5?w=1000'
  },
  {
    name: 'Франция',
    city: 'Париж',
    description: 'Атмосферные кафе, музеи и прогулки по красивым улицам.',
    image: 'https://images.unsplash.com/photo-1502602898657-3e91760cbb34?w=1000'
  },
  {
    name: 'Япония',
    city: 'Киото',
    description: 'Древние храмы, японские сады и удивительная культура.',
    image: 'https://images.unsplash.com/photo-1493976040374-85c8e12f0c0e?w=1000'
  },
  {
    name: 'Норвегия',
    city: 'Берген',
    description: 'Живописные фьорды, горы и скандинавская природа.',
    image: 'https://images.unsplash.com/photo-1531366936337-7c912a4589a7?w=1000'
  },
  {
    name: 'Испания',
    city: 'Барселона',
    description: 'Солнечные пляжи и средиземноморская кухня.',
    image: 'https://images.unsplash.com/photo-1583422409516-2895a77efded?w=1000'
  },
  {
    name: 'Греция',
    city: 'Санторини',
    description: 'Белоснежные домики и красивые морские пейзажи.',
    image: 'https://images.unsplash.com/photo-1613490493576-7fde63acd811?w=1000'
  },
  {
    name: 'Швейцария',
    city: 'Люцерн',
    description: 'Альпийские горы, чистые озёра и уютные города.',
    image: 'https://images.unsplash.com/photo-1530122037265-a5f1f91d3b99?w=1000'
  },
  {
    name: 'Португалия',
    city: 'Лиссабон',
    description: 'Океан, исторические трамваи и красочные улицы.',
    image: 'https://images.unsplash.com/photo-1555881400-74d7acaacd8b?w=1000'
  }
]


const colors = [
  '#66855d',
  '#e4ebdd',
  '#a7b99a',
  '#eee5d4'
]

const sectorAngle = 360 / countries.length

function TravelWheel() {
  const [rotation, setRotation] = useState(0)
  const [spinning, setSpinning] = useState(false)
  const [selectedIndex, setSelectedIndex] = useState(null)
  const [result, setResult] = useState(null)

  function spinWheel() {
    if (spinning) return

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

          <div className="wheel-wrapper">

            <div className="wheel-pointer" />

            <div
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

                  return (
                    <g key={country.name}>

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

                      <text
                        x={textX}
                        y={textY}
                        textAnchor="middle"
                        dominantBaseline="middle"
                        fontSize="14"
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
                        {country.name}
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

          <p className="wheel-note">
            {countries.length} направлений для новых открытий
          </p>

        </section>

        <section
          className="wheel-result"
          aria-live="polite"
        >

          {result ? (
  <div className="wheel-result-content">

    <img
      className="wheel-country-photo"
      src={result.image}
      alt={result.name}
    />

              <span className="wheel-result-label">
                <Sparkles size={16} />
                Твоё следующее направление
              </span>

              <h2>{result.name}</h2>

              <div className="wheel-city">
                <MapPin size={18} />
                {result.city}
              </div>

              <p>{result.description}</p>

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
