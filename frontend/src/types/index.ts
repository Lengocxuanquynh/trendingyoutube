export interface Video {
  video_id: string;
  title: string;
  channel_name: string;
  channel_id: string;
  channel_url?: string;
  view_count: number;
  published_date?: string;
  upload_date_formatted?: string;
  thumbnail_url: string;
  tags?: string[];
}

export type TabId =
  | 'tab-home'
  | 'tab-hunter'
  | 'tab-spy'
  | 'tab-ai'
  | 'tab-seo'
  | 'tab-audio'
  | 'tab-bkt'
  | 'tab-policy'
  | 'tab-tracking'
  | 'tab-settings';

export interface HunterCriteria {
  seed_keyword: string;
  min_subs: number;
  max_subs: number;
  min_views: number;
  min_videos: number;
  max_videos: number;
  channel_max_age_months: number;
  min_outlier_ratio: number;
  require_faceless: boolean;
  country: string;
}

export interface HunterChannel {
  channel_id: string;
  channel_title: string;
  subscriber_count: number;
  view_count: number;
  video_count: number;
  published_at?: string;
  avatar_url?: string;
  country?: string;
  description?: string;
  is_faceless?: boolean;
  monetization_status?: string;
  avg_views_last_10?: number;
  outlier_score?: number;
}

export interface HunterProgress {
  is_running?: boolean;
  percent?: number;
  progress_percent?: number;
  current_keyword?: string;
  found_count?: number;
  found_channels?: number;
  channels_found?: number;
  target_count?: number;
  target_channels?: number;
  valid_count?: number;
  message?: string;
  status_message?: string;
  is_completed?: boolean;
  is_stopped?: boolean;
  results?: HunterChannel[];
}

export interface SpyVideo {
  video_id: string;
  title: string;
  views: number;
  published_at: string;
  thumbnail: string;
  duration?: string;
  outlier_ratio?: number;
}

export interface SpyChannelData {
  channel_id: string;
  channel_title: string;
  subscribers: number;
  views: number;
  videos_count: number;
  country: string;
  avatar_url: string;
  created_at: string;
  description: string;
  avg_views_recent: number;
  upload_frequency?: string;
  top_tags?: { tag: string; count: number }[];
  recent_videos: SpyVideo[];
  content_strategy?: string;
}

export interface AIEvalData {
  niche_name: string;
  faceless_score: number;
  monetization_potential: string;
  risk_level: string;
  summary: string;
  pros: string[];
  cons: string[];
  suggested_angles: string[];
  production_tips: string[];
}

export interface SEOCleanData {
  cleaned_title: string;
  high_ctr_titles: string[];
  seo_tags: string[];
  tags_string: string;
  optimized_description: string;
}

export interface AudioItem {
  id?: string;
  title: string;
  author: string;
  usage_count: number | string;
  category: string;
  youtube_url: string;
  thumbnail?: string;
}

export interface BKTCheckResult {
  channel_id: string;
  channel_name: string;
  is_monetized: boolean;
  confidence: string;
  reason: string;
  signals: { name: string; status: boolean; detail: string }[];
}

export interface PolicyCheckResult {
  risk_score: number;
  is_safe: boolean;
  flags: string[];
  violations: { rule: string; severity: string; explanation: string }[];
  recommendations: string[];
}

export interface TrackingChannelItem {
  id: number;
  channel_id: string;
  channel_title: string;
  avatar_url: string;
  subscribers: number;
  views: number;
  videos: number;
  last_sync: string;
  daily_growth_views?: number;
  daily_growth_subs?: number;
}

export interface SettingsData {
  youtube_api_keys: string[];
  active_key_index: number;
  ai_provider: string;
  ai_api_key: string;
  ai_model: string;
  quota_saver: boolean;
}
