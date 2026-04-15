import React, { useEffect, useState, lazy, Suspense } from "react";
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import Header from "./components/Header/Header";
import { authAPI } from "./services/api";
import "./App.css";

import Login from "./components/Auth/Login";
import Signup from "./components/Auth/Signup";
import AddRecord from "./components/AddRecord/AddRecord";
import Savings from "./components/Savings/Savings";
import Balance from "./components/Balance/Balance";
import Transactions from "./components/Transactions/Transactions";
import SEO from "./components/SEO/SEO";

const AdminPanel   = lazy(() => import('./components/AdminPanel/AdminPanel'));
const SearchPage   = lazy(() => import('./pages/SearchPage/SearchPage'));
const FilesPage    = lazy(() => import('./pages/FilesPage/FilesPage'));
const CurrencyPage = lazy(() => import('./pages/CurrencyPage/CurrencyPage'));

function PageLoader() {
  return (
    <div style={{
      display: 'flex', alignItems: 'center', justifyContent: 'center',
      minHeight: '50vh', color: '#6b7280', fontSize: '16px'
    }}>
      Загрузка...
    </div>
  );
}

const isAuthenticated = () => !!localStorage.getItem('token');

const ProtectedRoute = ({ children }) => {
  if (!isAuthenticated()) return <Navigate to="/login" />;
  return children;
};

const HOME_JSONLD = {
  "@context": "https://schema.org",
  "@type": "WebApplication",
  "name": "FinTrack",
  "description": "Личный финансовый учёт",
  "url": "http://localhost:3000",
  "applicationCategory": "FinanceApplication",
  "operatingSystem": "Web",
  "offers": { "@type": "Offer", "price": "0", "priceCurrency": "RUB" }
};

function NotFound() {
  return (
    <div style={{
      display: 'flex', flexDirection: 'column', alignItems: 'center',
      justifyContent: 'center', minHeight: '60vh', textAlign: 'center', padding: '40px'
    }}>
      <SEO title="404 — Страница не найдена" description="Страница не существует" noindex={true} />
      <h1 style={{ fontSize: '80px', margin: '0', color: '#e5e7eb' }}>404</h1>
      <h2 style={{ color: '#374151', marginBottom: '10px' }}>Страница не найдена</h2>
      <p style={{ color: '#6b7280', marginBottom: '30px' }}>Запрашиваемая страница не существует</p>
      <a href="/" style={{
        background: '#0060DE', color: 'white', padding: '12px 24px',
        borderRadius: '8px', textDecoration: 'none', fontWeight: '600'
      }}>
        На главную
      </a>
    </div>
  );
}

function MainApp() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadUserData = async () => {
      try {
        const userData = await authAPI.getMe();
        setUser(userData);
        localStorage.setItem('user', JSON.stringify(userData));
      } catch (error) {
        localStorage.removeItem('token');
        localStorage.removeItem('user');
      } finally {
        setLoading(false);
      }
    };
    if (isAuthenticated()) loadUserData();
    else setLoading(false);
  }, []);

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    window.location.href = '/login';
  };

  if (loading) {
    return (
      <div className="app-content">
        <SEO title="FinTrack — Личный финансовый учёт" description="Управляйте финансами" canonical="/" />
        <div className="app-title"><h1>Личный финансовый учёт</h1><p>Загрузка...</p></div>
      </div>
    );
  }

  return (
    <div className="app-content">
      <SEO
        title="FinTrack — Личный финансовый учёт"
        description="Управляйте доходами, расходами и накоплениями. Курсы валют ЦБ РФ."
        canonical="/"
        jsonLd={HOME_JSONLD}
      />
      <div className="app-title">
        <h1>Личный финансовый учёт</h1>
        <p>Управляй своими финансами просто и эффективно</p>
        {user && (
          <div style={{ textAlign: 'center', marginTop: '10px' }}>
            <div style={{ marginBottom: '10px', color: '#666' }}>
              Вы вошли как: <strong>{user.username}</strong>
              {user.role === "ADMIN" && <span style={{ color: '#0060DE', marginLeft: '8px' }}>(Администратор)</span>}
            </div>
            <button onClick={handleLogout} style={{
              background: '#dc3545', color: 'white', border: 'none',
              padding: '8px 16px', borderRadius: '6px', cursor: 'pointer', fontSize: '14px'
            }}>
              Выйти из системы
            </button>
          </div>
        )}
      </div>

      <div className="main-grid">
        <div className="grid-item"><AddRecord /></div>
        <div className="grid-item"><Savings /></div>
        <div className="grid-item"><Balance /></div>
      </div>

      <div className="transactions-fullwidth">
        <div className="transactions-container"><Transactions /></div>
      </div>

      {user?.role === "ADMIN" && (
        <Suspense fallback={<PageLoader />}>
          <AdminPanel currentUser={user} />
        </Suspense>
      )}
    </div>
  );
}

export default function App() {
  return (
    <Router>
      <div className="app">
        <Header />
        <Routes>
          <Route path="/login"  element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/" element={<ProtectedRoute><MainApp /></ProtectedRoute>} />
          <Route path="/search" element={
            <ProtectedRoute><Suspense fallback={<PageLoader />}><SearchPage /></Suspense></ProtectedRoute>
          } />
          <Route path="/files" element={
            <ProtectedRoute><Suspense fallback={<PageLoader />}><FilesPage /></Suspense></ProtectedRoute>
          } />
          <Route path="/currency" element={
            <ProtectedRoute><Suspense fallback={<PageLoader />}><CurrencyPage /></Suspense></ProtectedRoute>
          } />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </div>
    </Router>
  );
}