
import { useState } from 'react'
import { ChevronLeft, ChevronRight } from 'lucide-react'

function TravelCalendar() {
  const today = new Date()

  const [month, setMonth] = useState(
    new Date(today.getFullYear(), today.getMonth(), 1)
  )

  const year = month.getFullYear()
  const monthIndex = month.getMonth()

  const firstDay = (new Date(year, monthIndex, 1).getDay() + 6) % 7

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

  function changeMonth(direction) {
    setMonth(new Date(year, monthIndex + direction, 1))
  }

  return (
    <section className="calendar-panel">
      <h2>Календарь</h2>

      <div className="calendar-header">
        <button onClick={() => changeMonth(-1)}
          aria-label="Предыдущий месяц">
          <ChevronLeft size={19} />
        </button>

        <strong>
          {month.toLocaleDateString('ru-RU', {
            month: 'long',
            year: 'numeric'
          })}
        </strong>

        <button onClick={() => changeMonth(1)}
          aria-label="Следующий месяц">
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
          const isToday =
            day === today.getDate() &&
            monthIndex === today.getMonth() &&
            year === today.getFullYear()

          return (
            <div
              key={index}
              className={`calendar-date ${isToday ? 'today' : ''}`}
            >
              {day}
            </div>
          )
        })}
      </div>
    </section>
  )
}

export default TravelCalendar
