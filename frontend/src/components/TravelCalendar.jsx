
import { useState } from 'react'
import {
  ChevronLeft,
  ChevronRight,
  MapPin
} from 'lucide-react'

function dateKey(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')

  return `${year}-${month}-${day}`
}

function formatDate(date) {
  return new Date(date + 'T00:00:00')
    .toLocaleDateString('ru-RU')
}

function TravelCalendar({ trips = [] }) {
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
    setMonth(new Date(year, monthIndex + direction, 1))
    setSelectedDate(null)
  }

  return (
    <section className="calendar-panel">

      <h2>Календарь</h2>

      <div className="calendar-header">

        <button
          onClick={() => changeMonth(-1)}
          aria-label="Предыдущий месяц"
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
        >
          <ChevronRight size={19} />
        </button>

      </div>

      <div className="calendar-days">

        {['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
          .map(day => (
            <span className="weekday" key={day}>
              {day}
            </span>
          ))}

        {days.map((day, index) => {
          if (day === null) {
            return (
              <div
                key={`empty-${index}`}
                className="calendar-date"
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

          const className = [
            'calendar-date',
            isToday ? 'today' : '',
            isPlanned ? 'calendar-planned' : '',
            isVisited ? 'calendar-visited' : '',
            selectedDate === date ? 'calendar-selected' : ''
          ].filter(Boolean).join(' ')

          return (
            <button
              key={date}
              className={className}
              aria-pressed={selectedDate === date}
              aria-label={`${formatDate(date)}, поездок: ${dayTrips.length}`}
              onClick={() => setSelectedDate(
                selectedDate === date ? null : date
              )}
              title={dayTrips.map(trip =>
                trip.title
              ).join(', ')}
            >
              {day}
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
            <div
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

            </div>
          ))
        )}

        {selectedDate && (
          <button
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
