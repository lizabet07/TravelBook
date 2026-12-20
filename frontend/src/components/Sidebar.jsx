import { useState } from 'react'
import { NavLink } from 'react-router-dom'

import {
  Plane,
  LayoutDashboard,
  Luggage,
  Compass,
  Heart,
  CalendarDays,
  Wallet,
  BarChart3,
  UserRound,
  Settings,
  Shuffle,
  Menu,
  X,
  Shield
} from 'lucide-react'

const menu = [
  { name: 'Главная', path: '/', icon: LayoutDashboard },
  { name: 'Путешествия', path: '/trips', icon: Luggage },
  { name: 'Каталог мест', path: '/places', icon: Compass },
  { name: 'Избранное', path: '/favorites', icon: Heart },
  { name: 'Календарь', path: '/calendar', icon: CalendarDays },
  { name: 'Бюджет', path: '/budget', icon: Wallet },
  { name: 'Колесо путешествий', path: '/wheel', icon: Shuffle },
  { name: 'Статистика', path: '/statistics', icon: BarChart3 },
  { name: 'Профиль', path: '/profile', icon: UserRound },
  { name: 'Настройки', path: '/settings', icon: Settings }
]

const adminItem = { name: 'Администрирование', path: '/admin', icon: Shield }

function Sidebar({ isAdmin }) {
  const [menuOpen, setMenuOpen] = useState(false)
  const items = isAdmin ? [...menu, adminItem] : menu

  return (
    <aside className={`sidebar ${menuOpen ? 'mobile-open' : ''}`}>

      <div className="sidebar-top">

        <div className="brand">
          <Plane size={27} />
          <span>TravelBook</span>
        </div>

        <button
          type="button"
          className="mobile-menu-toggle"
          onClick={() => setMenuOpen(prev => !prev)}
          aria-label={menuOpen ? 'Закрыть меню' : 'Открыть меню'}
          aria-expanded={menuOpen}
          aria-controls="travelbook-navigation"
        >
          {menuOpen ? <X size={25} /> : <Menu size={25} />}
        </button>

      </div>

      <p className="menu-label">МЕНЮ</p>

      <nav
        className="sidebar-menu"
        id="travelbook-navigation"
      >
        {items.map(({ name, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === '/'}
            onClick={() => setMenuOpen(false)}
            className={({ isActive }) =>
              `menu-item ${isActive ? 'active' : ''}`
            }
          >
            <Icon size={20} />
            <span>{name}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-footer">
        <p>TravelBook © 2026</p>
        <span>Мир ждёт тебя</span>
      </div>

    </aside>
  )
}

export default Sidebar
