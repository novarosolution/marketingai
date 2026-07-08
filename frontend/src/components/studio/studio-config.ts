/** Studio content types, image presets, and platform limits. */

export type ContentKind =
  | "blog"
  | "social_caption"
  | "ad_copy"
  | "email"
  | "seo"
  | "landing_page"
  | "product_description"
  | "video_script"
  | "bio"
  | "hashtags_keywords";

export const CONTENT_TYPES: {
  id: ContentKind;
  label: string;
  placeholder: string;
  showPlatform?: boolean;
}[] = [
  { id: "blog", label: "Blog / Article", placeholder: "Article topic or working title…" },
  { id: "social_caption", label: "Social Caption", placeholder: "Post topic or hook…", showPlatform: true },
  { id: "ad_copy", label: "Ad Copy", placeholder: "Offer, product, or campaign goal…", showPlatform: true },
  { id: "email", label: "Email", placeholder: "Email purpose or campaign…" },
  { id: "seo", label: "SEO Content", placeholder: "Target keyword or page topic…" },
  { id: "landing_page", label: "Landing Page", placeholder: "Page offer or conversion goal…" },
  { id: "product_description", label: "Product Description", placeholder: "Product or service name…" },
  { id: "video_script", label: "Video / Reel Script", placeholder: "Video topic or hook…", showPlatform: true },
  { id: "bio", label: "Bio / About", placeholder: "Brand or profile context…", showPlatform: true },
  { id: "hashtags_keywords", label: "Hashtags & Keywords", placeholder: "Niche or campaign theme…" },
];

export const PLATFORMS = [
  { id: "ig", label: "Instagram", limit: 2200 },
  { id: "fb", label: "Facebook", limit: 63206 },
  { id: "linkedin", label: "LinkedIn", limit: 3000 },
  { id: "x", label: "X (Twitter)", limit: 280 },
  { id: "meta", label: "Meta Ads", limit: 0 },
  { id: "google", label: "Google Ads", limit: 0 },
];

export const ASPECT_PRESETS = [
  { id: "1:1", label: "1:1 Square", w: 1024, h: 1024 },
  { id: "4:5", label: "4:5 Portrait", w: 896, h: 1120 },
  { id: "9:16", label: "9:16 Story/Reel", w: 768, h: 1344 },
  { id: "16:9", label: "16:9 Landscape", w: 1344, h: 768 },
  { id: "ig_post", label: "IG Post", w: 1080, h: 1080 },
  { id: "ig_story", label: "IG Story", w: 1080, h: 1920 },
  { id: "fb_post", label: "FB Post", w: 1200, h: 630 },
  { id: "linkedin", label: "LinkedIn", w: 1200, h: 627 },
  { id: "youtube_thumb", label: "YouTube Thumb", w: 1280, h: 720 },
];

export const STYLE_PRESETS = [
  { id: "", label: "Auto (brand)" },
  { id: "photo", label: "Photo" },
  { id: "illustration", label: "Illustration" },
  { id: "3d", label: "3D" },
  { id: "minimal", label: "Minimal" },
  { id: "watercolor", label: "Watercolor" },
  { id: "cinematic", label: "Cinematic" },
];

export const QUICK_EDIT_ACTIONS = [
  { id: "shorter", label: "Shorter" },
  { id: "longer", label: "Longer" },
  { id: "change_tone", label: "Change tone" },
  { id: "translate_hi", label: "Hindi" },
  { id: "translate_gu", label: "Gujarati" },
];

export const STUDIO_TABS = ["Create", "Images", "History", "Templates", "Library", "Brand Kit"] as const;
