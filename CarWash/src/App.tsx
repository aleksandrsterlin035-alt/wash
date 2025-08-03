import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { Toaster } from 'react-hot-toast';
import Header from './components/Header';
import Footer from './components/Footer';
import Home from './pages/Home';
import Services from './pages/Services';
import Booking from './pages/Booking';
import Prices from './pages/Prices';
import Contact from './pages/Contact';
import Admin from './pages/Admin';
import Login from './pages/Login';
import ProtectedRoute from './components/ProtectedRoute';
import AuthModal from './components/AuthModal';
import InstallBanner from './components/InstallBanner';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { registerServiceWorker } from './utils/pwa';
import './App.css';

const AppContent: React.FC = () => {
  const { isAuthModalOpen, closeAuthModal, handleLogin } = useAuth();

  // Регистрируем Service Worker
  React.useEffect(() => {
    registerServiceWorker();
  }, []);

  return (
    <Router>
      <div className="App">
        <Header />
        <main>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/services" element={<Services />} />
            <Route path="/booking" element={<Booking />} />
            <Route path="/prices" element={<Prices />} />
            <Route path="/contact" element={<Contact />} />
            <Route path="/login" element={<Login />} />
            <Route path="/admin" element={
              <ProtectedRoute>
                <Admin />
              </ProtectedRoute>
            } />
          </Routes>
        </main>
        <Footer />
        
        {/* Global Auth Modal */}
        <AuthModal
          isOpen={isAuthModalOpen}
          onClose={closeAuthModal}
          onLogin={handleLogin}
        />
        
        <Toaster position="top-right" />
        
        {/* PWA Install Banner */}
        <InstallBanner />
      </div>
    </Router>
  );
};

function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}

export default App;
