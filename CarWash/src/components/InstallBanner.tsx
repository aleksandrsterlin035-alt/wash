import React, { useState, useEffect } from 'react';
import { Download, X } from 'lucide-react';
import './InstallBanner.css';

const InstallBanner: React.FC = () => {
  const [showBanner, setShowBanner] = useState(false);
  const [deferredPrompt, setDeferredPrompt] = useState<any>(null);

  useEffect(() => {
    // Проверяем, не установлено ли уже приложение
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches ||
                        (window.navigator as any).standalone === true;
    
    if (!isStandalone) {
      // Слушаем событие beforeinstallprompt
      const handleBeforeInstallPrompt = (e: any) => {
        e.preventDefault();
        setDeferredPrompt(e);
        setShowBanner(true);
      };

      window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt);

      return () => {
        window.removeEventListener('beforeinstallprompt', handleBeforeInstallPrompt);
      };
    }
  }, []);

  const handleInstall = async () => {
    if (deferredPrompt) {
      deferredPrompt.prompt();
      const { outcome } = await deferredPrompt.userChoice;
      
      if (outcome === 'accepted') {
        console.log('Пользователь установил приложение');
        setShowBanner(false);
      }
      
      setDeferredPrompt(null);
    }
  };

  const handleDismiss = () => {
    setShowBanner(false);
    // Сохраняем в localStorage, чтобы не показывать снова
    localStorage.setItem('installBannerDismissed', 'true');
  };

  // Не показываем баннер, если пользователь его уже закрыл
  if (!showBanner || localStorage.getItem('installBannerDismissed') === 'true') {
    return null;
  }

  return (
    <div className="install-banner">
      <div className="install-banner-content">
        <div className="install-banner-text">
          <Download size={20} />
          <span>Установите приложение для быстрого доступа</span>
        </div>
        <div className="install-banner-actions">
          <button onClick={handleInstall} className="install-btn">
            Установить
          </button>
          <button onClick={handleDismiss} className="dismiss-btn">
            <X size={16} />
          </button>
        </div>
      </div>
    </div>
  );
};

export default InstallBanner; 