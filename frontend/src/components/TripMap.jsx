
import { useState, useEffect } from 'react'

import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Popup,
  AttributionControl
} from 'react-leaflet'

import { MapPin, Globe } from 'lucide-react'
import { getTripMap } from '../api/trips'

import 'leaflet/dist/leaflet.css'
import './TripMap.css'

function hasCoordinates(item) {
  return (
    Number.isFinite(item.coordinates?.latitude) &&
    Number.isFinite(item.coordinates?.longitude) &&
    Math.abs(item.coordinates.latitude) <= 90 &&
    Math.abs(item.coordinates.longitude) <= 180
  )
}

function getPosition(item) {
  return [
    item.coordinates.latitude,
    item.coordinates.longitude
  ]
}

function TripMap({ token, tripId }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)

  const [showCities, setShowCities] = useState(true)
  const [showAttractions, setShowAttractions] = useState(true)

  useEffect(() => {
    if (!token || !tripId) return

    let active = true

    getTripMap(token, tripId)
      .then(result => {
        if (!active) return

        setData(result)
        setError('')
      })
      .catch(() => {
        if (active) {
          setError('Не удалось загрузить карту путешествия.')
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [token, tripId, reload])

  const cities = (data?.cities || [])
    .filter(hasCoordinates)

  const attractions = (data?.attractions?.items || [])
    .filter(hasCoordinates)

  const positions = [
    ...cities.map(getPosition),
    ...attractions.map(getPosition)
  ]

  const missingCoordinates =
    (data?.cities?.length || 0) +
    (data?.attractions?.items?.length || 0) -
    positions.length

  return (
    <section className="td-section trip-map-section">

      <div className="trip-map-header">
        <div>
          <h2>Карта путешествия</h2>
          <p>Все интересные места твоей поездки</p>
        </div>

        <Globe size={30} />
      </div>

      {loading ? (
        <div className="trip-map-empty">
          <Globe size={40} />
          <p>Загружаем карту...</p>
        </div>
      ) : error ? (
        <div className="trip-map-empty">

          <p>{error}</p>

          <button
            className="td-button"
            onClick={() => {
              setLoading(true)
              setError('')
              setReload(prev => prev + 1)
            }}
          >
            Повторить
          </button>

        </div>
      ) : positions.length === 0 ? (
        <div className="trip-map-empty">
          <MapPin size={40} />
          <p>Для мест этого путешествия пока нет координат.</p>
        </div>
      ) : (
        <>

          <div className="trip-map-filters">

            <button
              className={`trip-map-filter ${showCities ? 'active' : ''}`}
              aria-pressed={showCities}
              onClick={() => setShowCities(prev => !prev)}
            >
              <span className="map-dot city-dot" />
              Города ({cities.length})
            </button>

            <button
              className={`trip-map-filter ${showAttractions ? 'active' : ''}`}
              aria-pressed={showAttractions}
              onClick={() => setShowAttractions(prev => !prev)}
            >
              <span className="map-dot attraction-dot" />
              Достопримечательности ({attractions.length})
            </button>

          </div>

          <MapContainer
            key={`${tripId}-${positions.map(p => p.join(',')).join(';')}`}
            bounds={positions}
            boundsOptions={{
              padding: [35, 35],
              maxZoom: 13
            }}
            scrollWheelZoom={false}
            attributionControl={false}
            className="trip-leaflet-map"
          >
            <AttributionControl prefix="Leaflet" />

            <TileLayer
              url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              maxZoom={19}
            />

            {showAttractions && attractions.map(place => {
              const city = data.cities.find(
                item => item.id === place.city_id
              )

              return (
                <CircleMarker
                  key={`attraction-${place.id}`}
                  center={getPosition(place)}
                  radius={7}
                  pathOptions={{
                    color: '#ffffff',
                    weight: 2,
                    fillColor: '#5686b5',
                    fillOpacity: 1
                  }}
                >
                  <Popup>
                    <div className="trip-map-popup">

                      <span>Достопримечательность</span>

                      <h3>{place.name}</h3>

                      <p>{city?.name}</p>

                      {place.address && (
                        <p>{place.address}</p>
                      )}

                    </div>
                  </Popup>
                </CircleMarker>
              )
            })}

            {showCities && cities.map(city => {
              const country = data.countries.find(
                item => item.id === city.country_id
              )

              return (
                <CircleMarker
                  key={`city-${city.id}`}
                  center={getPosition(city)}
                  radius={10}
                  pathOptions={{
                    color: '#ffffff',
                    weight: 3,
                    fillColor: '#66855d',
                    fillOpacity: 1
                  }}
                >
                  <Popup>
                    <div className="trip-map-popup">

                      <span>Город путешествия</span>

                      <h3>{city.name}</h3>

                      <p>{country?.name}</p>

                      {city.region && (
                        <p>{city.region}</p>
                      )}

                    </div>
                  </Popup>
                </CircleMarker>
              )
            })}

          </MapContainer>

          <p className="trip-map-hint">
            Нажми на метку, чтобы узнать больше о месте.
            Используй кнопки + и − для изменения масштаба.
          </p>

          {missingCoordinates > 0 && (
            <p className="trip-map-hint">
              Мест без координат: {missingCoordinates}.
              Они пока не отображаются на карте.
            </p>
          )}

        </>
      )}

    </section>
  )
}

export default TripMap
