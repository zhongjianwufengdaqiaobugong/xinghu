/**
 * Compress image file on client side before upload.
 * Prevents mobile browser crashes caused by large camera photos.
 * @param {File} file - original image file
 * @param {Object} opts - { maxWidth: 1920, maxHeight: 1920, quality: 0.8 }
 * @returns {Promise<File>} compressed file
 */
export default function compressImage(file, opts = {}) {
  const { maxWidth = 1920, maxHeight = 1920, quality = 0.8 } = opts
  return new Promise((resolve) => {
    // Skip non-image or already small files (< 200KB)
    if (!file.type.startsWith('image/') || file.size < 200 * 1024) {
      return resolve(file)
    }
    const img = new Image()
    img.onload = () => {
      let { width, height } = img
      // Scale down if exceeds max dimensions
      if (width > maxWidth || height > maxHeight) {
        const ratio = Math.min(maxWidth / width, maxHeight / height)
        width = Math.round(width * ratio)
        height = Math.round(height * ratio)
      }
      const canvas = document.createElement('canvas')
      canvas.width = width
      canvas.height = height
      const ctx = canvas.getContext('2d')
      ctx.drawImage(img, 0, 0, width, height)
      canvas.toBlob(
        (blob) => {
          if (blob) {
            const compressed = new File([blob], file.name, { type: 'image/jpeg', lastModified: Date.now() })
            resolve(compressed)
          } else {
            resolve(file)
          }
        },
        'image/jpeg',
        quality
      )
      // Release memory
      URL.revokeObjectURL(img.src)
    }
    img.onerror = () => resolve(file)
    img.src = URL.createObjectURL(file)
  })
}
