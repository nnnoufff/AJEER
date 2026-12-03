// Session: token + role. Member 4. Real auth replaces the mock later.
import { createContext, useContext, useState } from 'react'

const SessionContext = createContext(null)

export function SessionProvider({ children }) {
  const [session, setSession] = useState({ token: null, role: 'staff', userId: null })
  return <SessionContext.Provider value={{ session, setSession }}>{children}</SessionContext.Provider>
}

export function useSession() {
  return useContext(SessionContext)
}
