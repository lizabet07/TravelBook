
import { useState } from 'react'
import {
  ChevronLeft,
  ChevronRight,
  MapPin
} from 'lucide-react'
import { Link } from 'react-router-dom'

import './TravelCalendarPage.css'

function dateKey(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')

  return `${year}-${month}-${day}`
}

function formatDate(date) {
  if (!date) return ''

  return new Date(date + 'T00:00:00')
    .toLocaleDateString('ru-RU')
}

function TravelCalendar({ trips = [], variant = 'home' }) {
  const isPage = variant === 'page'

  const today = new Date()

  const [month, setMonth] = useState(
    new Date(today.getFullYear(), today.getMonth(), 1)
  )

  const [selectedDate, setSelectedDate] = useState(null)

  const year = month.getFullYear()
  const monthIndex = month.getMonth()

  const firstDay =
    (new Date(year, monthIndex, 1).getDay() + 6) % 7

  const daysInMonth = new Date(
    year,
    monthIndex + 1,
    0
  ).getDate()

  const days = [
    ...Array(firstDay).fill(null),
    ...Array.from(
      { length: daysInMonth },
      (_, i) => i + 1
    )
  ]

  const datedTrips = trips.filter(trip =>
    trip.start_date &&
    trip.end_date &&
    trip.status !== 'wishlist'
  )

  const monthStart = dateKey(
    new Date(year, monthIndex, 1)
  )

  const monthEnd = dateKey(
    new Date(year, monthIndex + 1, 0)
  )

  const monthTrips = datedTrips.filter(trip =>
    trip.start_date <= monthEnd &&
    trip.end_date >= monthStart
  )

  function getTripsForDate(date) {
    return datedTrips.filter(trip =>
      trip.start_date <= date &&
      trip.end_date >= date
    )
  }

  const displayedTrips = selectedDate
    ? getTripsForDate(selectedDate)
    : monthTrips

  function changeMonth(direction) {
    setMonth(
      new Date(year, monthIndex + direction, 1)
    )
    setSelectedDate(null)
  }

  return (
    <section
      className={
        isPage
          ? 'calendar-panel calendar-panel--page'
          : 'calendar-panel'
      }
    >
      <h2>Календарь</h2>

      <div className="calendar-header">

        <button
          onClick={() => changeMonth(-1)}
          aria-label="Предыдущий месяц"
          type="button"
        >
          <ChevronLeft size={19} />
        </button>

        <strong>
          {month.toLocaleDateString('ru-RU', {
            month: 'long',
            year: 'numeric'
          })}
        </strong>

        <button
          onClick={() => changeMonth(1)}
          aria-label="Следующий месяц"
          type="button"
        >
          <ChevronRight size={19} />
        </button>

      </div>

      <div className="calendar-days">

        {['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'].map(day => (
          <span className="weekday" key={day}>
            {day}
          </span>
        ))}

        {days.map((day, index) => {
          if (day === null) {
            return (
              <div
                key={`empty-${index}`}
                className={
                  isPage
                    ? 'calendar-page-empty'
                    : 'calendar-date'
                }
              />
            )
          }

          const date = dateKey(
            new Date(year, monthIndex, day)
          )

          const isToday = date === dateKey(today)

          const dayTrips = getTripsForDate(date)

          const isPlanned = dayTrips.some(
            trip => trip.status === 'planned'
          )

          const isVisited = dayTrips.some(
            trip => trip.status === 'visited'
          )

          const isSelected = selectedDate === date

          const homeClassName = [
            'calendar-date',
            isToday ? 'today' : '',
            isPlanned ? 'calendar-planned' : '',
            isVisited ? 'calendar-visited' : '',
            isSelected ? 'calendar-selected' : ''
          ].filter(Boolean).join(' ')

          const pageClassName = [
            'calendar-page-day',
            isToday ? 'today' : '',
            isPlanned ? 'has-planned' : '',
            isVisited ? 'has-visited' : '',
            isSelected ? 'calendar-selected' : ''
          ].filter(Boolean).join(' ')

          return (
            <button
              key={date}
              type="button"
              className={
                isPage
                  ? pageClassName
                  : homeClassName
              }
              aria-pressed={isSelected}
              aria-label={`${formatDate(date)}, поездок: ${dayTrips.length}`}
              onClick={() =>
                setSelectedDate(
                  isSelected ? null : date
                )
              }
              title={dayTrips.map(trip =>
                trip.title
              ).join(', ')}
            >

              {isPage ? (
                <>
                  <span className="calendar-page-number">
                    {day}
                  </span>

                  <div className="calendar-page-trips">

                    {dayTrips.slice(0, 2).map(trip => (
                      <span
                        key={trip.id}
                        className={
                          `calendar-page-trip ${
                            trip.status === 'visited'
                              ? 'visited'
                              : 'planned'
                          }`
                        }
                      >
                        {trip.title}
                      </span>
                    ))}

                    {dayTrips.length > 2 && (
                      <span className="calendar-page-more">
                        +{dayTrips.length - 2} ещё
                      </span>
                    )}

                  </div>
                </>
              ) : (
                day
              )}

            </button>
          )
        })}

      </div>

      <div className="calendar-legend">

        <span>
          <i className="legend-planned" />
          Запланировано
        </span>

        <span>
          <i className="legend-visited" />
          Посещено
        </span>

      </div>

      <div className="calendar-trip-list">

        <h3>
          {selectedDate
            ? formatDate(selectedDate)
            : 'Поездки в этом месяце'}
        </h3>

        {displayedTrips.length === 0 ? (
          <p className="calendar-no-trips">
            Нет путешествий
          </p>
        ) : (
          displayedTrips.map(trip => (
            <Link
              to={`/trips/${trip.id}`}
              className="calendar-trip-item"
              key={trip.id}
            >
              <MapPin size={19} />

              <div>
                <strong>{trip.title}</strong>

                <p>
                  {formatDate(trip.start_date)}
                  {' — '}
                  {formatDate(trip.end_date)}
                </p>
              </div>

            </Link>
          ))
        )}

        {selectedDate && (
          <button
            type="button"
            className="calendar-reset"
            onClick={() => setSelectedDate(null)}
          >
            Показать весь месяц
          </button>
        )}

      </div>

    </section>
  )
}

export default TravelCalendar
