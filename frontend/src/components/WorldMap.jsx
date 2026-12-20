
import { useState, useEffect } from 'react'

import {
  MapContainer,
  GeoJSON,
  CircleMarker,
  Popup
} from 'react-leaflet'

import { Globe } from 'lucide-react'
import { request } from '../api/client'

import 'leaflet/dist/leaflet.css'
import './WorldMap.css'

const colors = {
  visited: '#66855d',
  planned: '#dfb66f',
  wishlist: '#8bb6d7',
  unknown: '#e4e9e1'
}

const labels = {
  visited: 'Посещено',
  planned: 'Запланировано',
  wishlist: 'Хочу посетить',
  unknown: 'Пока нет путешествий'
}

function getCode(feature) {
  return feature.properties['ISO3166-1-Alpha-2']
}

function WorldMap({ token }) {
  const [geometry, setGeometry] = useState(null)
  const [data, setData] = useState(null)
  const [selected, setSelected] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    if (!token) return

    let active = true

    Promise.all([
      fetch(`${import.meta.env.BASE_URL}countries.geojson`)
        .then(response => {
          if (!response.ok) {
            throw new Error('Не удалось загрузить контуры стран')
          }

          return response.json()
        }),

      request('/users/me/map', { token })
    ])
      .then(([geoData, mapData]) => {
        if (!active) return

        setGeometry(geoData)
        setData(mapData)
        setSelected(null)
        setError('')
      })
      .catch(err => {
        if (active) {
          setError(
            err.message || 'Не удалось загрузить карту'
          )
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [token, reload])

  const countries = data?.countries || []

  const cities = (data?.visited_cities || [])
    .filter(city =>
      Number.isFinite(city.coordinates?.latitude) &&
      Number.isFinite(city.coordinates?.longitude)
    )

  const countryByCode = new Map(
    countries.map(country => [
      country.code.toUpperCase(),
      country
    ])
  )

  function getCountry(feature) {
    return countryByCode.get(getCode(feature))
  }

  function countryStyle(feature) {
    const country = getCountry(feature)

    return {
      fillColor:
        colors[country?.display_status] ||
        colors.unknown,
      fillOpacity: 1,
      color: '#ffffff',
      weight: 0.7
    }
  }

  function onEachCountry(feature, layer) {
    const country = getCountry(feature)

    let name = country?.name || feature.properties.name

    const code = getCode(feature)

    if (!country && /^[A-Z]{2}$/.test(code)) {
      try {
        name = new Intl.DisplayNames(
          ['ru'],
          { type: 'region' }
        ).of(code) || name
      } catch {
        // Используем название из GeoJSON
      }
    }

    const status = country?.display_status || 'unknown'

    const tooltip = document.createElement('span')
    tooltip.textContent = name

    layer.bindTooltip(tooltip)

    layer.on({
      click: () => {
        setSelected({
          name,
          status,
          statuses: country?.statuses || []
        })
      },

      mouseover: () => {
        layer.setStyle({
          weight: 2,
          color: '#66855d'
        })
      },

      mouseout: () => {
        layer.setStyle(countryStyle(feature))
      }
    })
  }

  const geometryCodes = new Set(
    (geometry?.features || []).map(getCode)
  )

  const missingCountries = countries.filter(
    country => !geometryCodes.has(country.code.toUpperCase())
  )

  if (!token) return null

  return (
    <section className="world-map-section">

      <div className="world-map-header">
        <div>
          <h2>Моя карта мира</h2>

          <p>
            Отмечай путешествия и открывай новые страны
          </p>
        </div>

        <Globe size={32} />
      </div>

      {loading ? (
        <div className="world-map-empty">
          <Globe size={45} />
          <p>Загружаем карту мира...</p>
        </div>
      ) : error ? (
        <div className="world-map-empty">
          <p>{error}</p>

          <button
            className="primary-button"
            onClick={() => {
              setLoading(true)
              setError('')
              setReload(prev => prev + 1)
            }}
          >
            Повторить
          </button>
        </div>
      ) : geometry && data ? (
        <>

          <div className="world-map-legend">

            {Object.entries(labels).map(([status, label]) => (
              <div key={status}>
                <span
                  style={{
                    background: colors[status]
                  }}
                />

                {status === 'unknown'
                  ? 'Остальные страны'
                  : label}
              </div>
            ))}

          </div>

          <MapContainer
            center={[25, 0]}
            zoom={1}
            minZoom={0}
            maxZoom={8}
            scrollWheelZoom={false}
            attributionControl={false}
            maxBounds={[
              [-85, -180],
              [85, 180]
            ]}
            className="world-leaflet-map"
          >

            <GeoJSON
              key={JSON.stringify(countries)}
              data={geometry}
              style={countryStyle}
              onEachFeature={onEachCountry}
            />

            {cities.map(city => (
              <CircleMarker
                key={city.id}
                center={[
                  city.coordinates.latitude,
                  city.coordinates.longitude
                ]}
                radius={5}
                pathOptions={{
                  color: '#ffffff',
                  weight: 2,
                  fillColor: '#344c36',
                  fillOpacity: 1
                }}
              >
                <Popup>
                  <strong>{city.name}</strong>

                  <p>Посещённый город</p>

                  {city.region && (
                    <p>{city.region}</p>
                  )}
                </Popup>
              </CircleMarker>
            ))}

          </MapContainer>

          <div className="world-map-credit">
            Географические данные:{' '}
            <a
              href="https://www.naturalearthdata.com/"
              target="_blank"
              rel="noopener noreferrer"
            >
              Natural Earth
            </a>
            {' · Leaflet'}
          </div>

          <div className="world-map-selected">

            {selected ? (
              <>
                <Globe size={26} />

                <div>
                  <h3>{selected.name}</h3>

                  <p>
                    {selected.statuses.length
                      ? selected.statuses
                          .map(status => labels[status])
                          .join(' · ')
                      : labels.unknown}
                  </p>
                </div>
              </>
            ) : (
              <>
                <Globe size={26} />

                <p>
                  Нажми на страну, чтобы узнать её статус
                </p>
              </>
            )}

          </div>

          {missingCountries.length > 0 && (
            <p className="world-map-credit">
              Страны без совпадающего контура:{' '}
              {missingCountries
                .map(country => country.name)
                .join(', ')}
            </p>
          )}

          <p className="world-map-credit">
            Посещённые города без координат:{' '}
            {(data.visited_cities || []).length - cities.length}
          </p>

        </>
      ) : null}

    </section>
  )
}

export default WorldMap
