
import TravelCalendar from '../components/TravelCalendar'
import { Plus, MapPin } from 'lucide-react'
import { Link } from 'react-router-dom'

const trips = [
  {
    id: 1,
    country: 'Италия',
    city: 'Рим',
    status: 'Запланировано',
    image: 'https://images.unsplash.com/photo-1552832230-c0197dd311b5?w=600'
  },
  {
    id: 2,
    country: 'Франция',
    city: 'Париж',
    status: 'Хочу посетить',
    image: 'https://images.unsplash.com/photo-1502602898657-3e91760cbb34?w=600'
  },
  {
    id: 3,
    country: 'Швейцария',
    city: 'Альпы',
    status: 'Посещено',
    image: 'https://images.unsplash.com/photo-1530122037265-a5f1f91d3b99?w=600'
  }
]

function Dashboard() {
  return (
    <div className="dashboard">

      <div className="page-header">
        <div>
          <h1>Привет, путешественник!</h1>
          <p>Куда отправимся в следующий раз?</p>
        </div>

        <Link to="/trips" className="primary-button">
          <Plus size={19} />
          Новая поездка
        </Link>
      </div>

      <div className="dashboard-top">

        <section className="destinations">
          <h2>Мои путешествия</h2>

          <div className="trip-grid">
            {trips.map(trip => (
              <article className="trip-card" key={trip.id}>
                <img src={trip.image} alt={trip.country} />

                <div className="trip-overlay">
                  <span className="trip-status">
                    {trip.status}
                  </span>

                  <h3>{trip.country}</h3>

                  <p>
                    <MapPin size={15} />
                    {trip.city}
                  </p>
                </div>
              </article>
            ))}
          </div>
        </section>

        <TravelCalendar />

      </div>

    </div>
  )
}

export default Dashboard
