import { useEffect, useState } from 'react'

const isStandalone = () =>
  window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true

const isIOS = () => /iphone|ipad|ipod/i.test(window.navigator.userAgent)

/**
 * Small "Install app" banner.
 * - Chrome/Edge/Android: uses the native install prompt.
 * - iOS Safari: shows the Share -> Add to Home Screen hint.
 * Hidden once installed or dismissed.
 */
export default function InstallPrompt() {
  const [deferred, setDeferred] = useState(null)
  const [showIOS, setShowIOS] = useState(false)
  const [dismissed, setDismissed] = useState(
    () => localStorage.getItem('nexamind_install_dismissed') === '1'
  )

  useEffect(() => {
    if (isStandalone()) return
    const onPrompt = (e) => {
      e.preventDefault()
      setDeferred(e)
    }
    const onInstalled = () => setDeferred(null)
    window.addEventListener('beforeinstallprompt', onPrompt)
    window.addEventListener('appinstalled', onInstalled)
    if (isIOS()) setShowIOS(true)
    return () => {
      window.removeEventListener('beforeinstallprompt', onPrompt)
      window.removeEventListener('appinstalled', onInstalled)
    }
  }, [])

  if (dismissed || isStandalone() || (!deferred && !showIOS)) return null

  const dismiss = () => {
    localStorage.setItem('nexamind_install_dismissed', '1')
    setDismissed(true)
  }

  const install = async () => {
    deferred.prompt()
    await deferred.userChoice
    setDeferred(null)
  }

  return (
    <div className="install-banner" role="dialog" aria-label="Install NexaMind">
      <img src="/icon-192.png" alt="" width="40" height="40" />
      <div className="install-text">
        <strong>Install NexaMind</strong>
        {deferred ? (
          <span>Use it like an app on this device.</span>
        ) : (
          <span>Tap Share, then “Add to Home Screen”.</span>
        )}
      </div>
      {deferred && (
        <button className="install-btn" onClick={install}>Install</button>
      )}
      <button className="install-close" onClick={dismiss} aria-label="Dismiss">×</button>
    </div>
  )
}
