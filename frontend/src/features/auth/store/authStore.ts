import { create } from 'zustand'

interface AuthState {
  token: string | null
  setToken: (token: string, keepSignedIn?: boolean) => void
  clear: () => void
}

const ACCESS_TOKEN_STORAGE_KEY = 'rootine-access-token'

function getStoredToken(): string | null {
  return typeof window === 'undefined'
    ? null
    : window.localStorage.getItem(ACCESS_TOKEN_STORAGE_KEY)
}

export const useAuthStore = create<AuthState>((set) => ({
  token: getStoredToken(),
  setToken: (token, keepSignedIn = false) => {
    if (typeof window !== 'undefined') {
      if (keepSignedIn) {
        window.localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, token)
      } else {
        window.localStorage.removeItem(ACCESS_TOKEN_STORAGE_KEY)
      }
    }
    set({ token })
  },
  clear: () => {
    if (typeof window !== 'undefined') {
      window.localStorage.removeItem(ACCESS_TOKEN_STORAGE_KEY)
    }
    set({ token: null })
  },
}))
