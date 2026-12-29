import { defineStore } from 'pinia'
import { ref } from 'vue'

const THEME_KEY = 'mmoda_theme'

export const useThemeStore = defineStore('theme', () => {
  const isDark = ref(false)

  function applyTheme(dark) {
    isDark.value = dark
    const root = document.documentElement
    if (dark) {
      root.classList.add('dark')
    } else {
      root.classList.remove('dark')
    }
    localStorage.setItem(THEME_KEY, dark ? 'dark' : 'light')
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY)
    if (saved === 'dark' || saved === 'light') {
      applyTheme(saved === 'dark')
    } else {
      const prefersDark =
        typeof window !== 'undefined' &&
        window.matchMedia &&
        window.matchMedia('(prefers-color-scheme: dark)').matches
      applyTheme(prefersDark)
    }
  }

  function toggleTheme() {
    applyTheme(!isDark.value)
  }

  return { isDark, initTheme, toggleTheme }
})
