/**
 * Beemint.ai — Firebase SDK Setup
 *
 * Diese Config-Werte kommen aus:
 *   Firebase Console → Project Settings → Your apps → Web app → firebaseConfig
 *
 * Für lokale Entwicklung: .env.local anlegen:
 *   VITE_FIREBASE_API_KEY=...
 *   VITE_FIREBASE_PROJECT_ID=...
 *   usw.
 */
import { initializeApp } from 'firebase/app'
import { getFirestore }   from 'firebase/firestore'
import { getStorage }     from 'firebase/storage'
import { getAuth }        from 'firebase/auth'

const firebaseConfig = {
  apiKey:            import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain:        import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId:         import.meta.env.VITE_FIREBASE_PROJECT_ID,
  storageBucket:     import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
  appId:             import.meta.env.VITE_FIREBASE_APP_ID,
}

const app = initializeApp(firebaseConfig)

export const db      = getFirestore(app)   // Firestore — Datenbank
export const storage = getStorage(app)     // Firebase Storage — Dateien
export const auth    = getAuth(app)        // Firebase Auth — Login
export default app
