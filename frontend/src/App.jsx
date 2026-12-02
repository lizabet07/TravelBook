
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Sidebar from './components/Sidebar'
import Dashboard from './pages/Dashboard'
import './App.css'

function Placeholder({ title }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        <p>Раздел находится в разработке</p>
      </div>
    </div>
  )
}

function App() {
  return (
    <BrowserRouter>
      <div className="app-layout">
        <Sidebar />

        <main className="main-content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/trips" element={<Placeholder title="Мои путешествия" />} />
            <Route path="/places" element={<Placeholder title="Каталог мест" />} />
            <Route path="/favorites" element={<Placeholder title="Избранное" />} />
            <Route path="/calendar" element={<Placeholder title="Календарь" />} />
            <Route path="/budget" element={<Placeholder title="Бюджет" />} />
            <Route path="/statistics" element={<Placeholder title="Статистика" />} />
            <Route path="/profile" element={<Placeholder title="Личный кабинет" />} />
            <Route path="/settings" element={<Placeholder title="Настройки" />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  )
}

export default App
