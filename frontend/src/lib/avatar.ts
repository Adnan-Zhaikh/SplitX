/**
 * The API's `avatarUrl` is either a picture URL, `preset:<id>` or empty.
 * Pictures are loaded through this site (`/media/...` is proxied to Django), so
 * they also work on phones and over HTTPS.
 */
export function resolveAvatar(value: string | null | undefined): { src: string | null; presetId: string | null } {
  if (!value) return { src: null, presetId: null };
  if (value.startsWith("preset:")) return { src: null, presetId: value.slice(7) };
  return { src: value.replace(/^https?:\/\/[^/]+(?=\/media\/)/, ""), presetId: null };
}
