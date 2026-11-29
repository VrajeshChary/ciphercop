/**
 * Client-side pre-upload validation and human-readable size helpers.
 * Server-side magic-byte and cv2.imdecode checks remain the authoritative boundary.
 */

export type UploadKind = 'image' | 'video' | 'evidence';

const MAX_IMAGE_BYTES = 10 * 1024 * 1024; // 10 MB
const MAX_VIDEO_BYTES = 200 * 1024 * 1024; // 200 MB
const ALLOWED_IMAGE_EXTS = ['.jpg', '.jpeg', '.png', '.webp'] as const;
const ALLOWED_VIDEO_EXTS = ['.mp4', '.avi', '.mov'] as const;

export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '0 B';
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }
  if (bytes >= 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${Math.round(bytes)} B`;
}

function hasAllowedExtension(filename: string, allowed: readonly string[]): boolean {
  const lower = filename.trim().toLowerCase();
  return allowed.some((ext) => lower.endsWith(ext));
}

export function validateUploadFile(file: File, kind: UploadKind): string | null {
  if (!file || file.size <= 0) {
    return `Rejected "${file?.name || 'file'}": file is empty (0 bytes).`;
  }

  if (kind === 'image') {
    if (!hasAllowedExtension(file.name, ALLOWED_IMAGE_EXTS)) {
      return `Unsupported image "${file.name}". Allowed: .jpg, .jpeg, .png, .webp.`;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      return `Image "${file.name}" (${formatFileSize(file.size)}) exceeds the 10 MB limit.`;
    }
  } else if (kind === 'video') {
    if (!hasAllowedExtension(file.name, ALLOWED_VIDEO_EXTS)) {
      return `Unsupported video "${file.name}". Allowed: .mp4, .avi, .mov.`;
    }
    if (file.size > MAX_VIDEO_BYTES) {
      return `Video "${file.name}" (${formatFileSize(file.size)}) exceeds the 200 MB limit.`;
    }
  }

  return null;
}
