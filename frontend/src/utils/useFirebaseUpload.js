/**
 * Beemint.ai — Firebase Storage Upload
 *
 * Vorteile gegenüber Backend-Upload:
 * - Dateien gehen direkt von Browser → Firebase Storage
 * - API-Server wird entlastet (kein 50MB durch Flask)
 * - Fortschrittsanzeige nativ über onStateChanged
 * - Signierte URLs für sicheren Zugriff
 *
 * Verwendung:
 *   const { upload, progress, url, error } = useFirebaseUpload()
 *   await upload(file, 'uploads/mein-dokument.pdf')
 */
import { ref } from 'vue'
import { storage } from '../firebase.js'
import { ref as storageRef, uploadBytesResumable, getDownloadURL } from 'firebase/storage'

export function useFirebaseUpload() {
  const progress  = ref(0)
  const url       = ref(null)
  const error     = ref(null)
  const uploading = ref(false)

  async function upload(file, path) {
    uploading.value = true
    error.value     = null
    progress.value  = 0

    return new Promise((resolve, reject) => {
      const fileRef  = storageRef(storage, path)
      const task     = uploadBytesResumable(fileRef, file)

      task.on('state_changed',
        (snapshot) => {
          progress.value = Math.round(
            (snapshot.bytesTransferred / snapshot.totalBytes) * 100
          )
        },
        (err) => {
          error.value     = err.message
          uploading.value = false
          reject(err)
        },
        async () => {
          url.value       = await getDownloadURL(task.snapshot.ref)
          uploading.value = false
          resolve(url.value)
        }
      )
    })
  }

  /**
   * Mehrere Dateien parallel hochladen.
   * Gibt Array von { url, name, path } zurück.
   */
  async function uploadMultiple(files, folder = 'uploads') {
    const results = await Promise.all(
      Array.from(files).map(async (file) => {
        const path = `${folder}/${Date.now()}_${file.name}`
        const downloadUrl = await upload(file, path)
        return { url: downloadUrl, name: file.name, path }
      })
    )
    return results
  }

  return { upload, uploadMultiple, progress, url, error, uploading }
}
