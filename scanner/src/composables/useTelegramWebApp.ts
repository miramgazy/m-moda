interface TelegramHapticFeedback {
  impactOccurred: (style: 'light' | 'medium' | 'heavy' | 'rigid' | 'soft') => void
  notificationOccurred: (type: 'error' | 'success' | 'warning') => void
}

interface TelegramWebAppInstance {
  initData?: string
  colorScheme?: 'light' | 'dark'
  ready: () => void
  expand: () => void
  close: () => void
  openLink?: (url: string) => void
  HapticFeedback?: TelegramHapticFeedback
}

declare global {
  interface Window {
    Telegram?: {
      WebApp?: TelegramWebAppInstance
    }
  }
}

export function useTelegramWebApp() {
  const webApp = window.Telegram?.WebApp

  function init() {
    try {
      webApp?.ready()
      webApp?.expand()
    } catch {
      // Ignore outside Telegram environment
    }
  }

  function getInitData(): string {
    return (webApp?.initData || '').trim()
  }

  function hapticImpact(style: 'light' | 'medium' | 'heavy' = 'medium') {
    try {
      webApp?.HapticFeedback?.impactOccurred(style)
    } catch {
      // Ignore when unsupported
    }
  }

  function hapticNotification(type: 'error' | 'success' | 'warning') {
    try {
      webApp?.HapticFeedback?.notificationOccurred(type)
    } catch {
      // Ignore when unsupported
    }
  }

  function openExternalLink(url: string) {
    if (webApp?.openLink) {
      webApp.openLink(url)
    } else {
      window.open(url, '_blank', 'noopener,noreferrer')
    }
  }

  function close() {
    try {
      webApp?.close()
    } catch {
      window.close()
    }
  }

  return {
    isInsideTelegram: Boolean(webApp && webApp.initData),
    init,
    getInitData,
    hapticImpact,
    hapticNotification,
    openExternalLink,
    close,
  }
}
