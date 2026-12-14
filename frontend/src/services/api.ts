

import axios from "axios";

interface LocationPayload {
  latitude?: number;
  longitude?: number;
  [key: string]: unknown;
}

export interface City {
  key: string;
  label: string;
  latitude: number;
  longitude: number;
}

export interface WeatherData {
  temperature_c?: number | null;
  feels_like_c?: number | null;
  humidity_percent?: number | null;
  pressure_hpa?: number | null;
  wind_speed_mps?: number | null;
  condition?: string;
  source?: string;
  rainfall_mm?: number | null;
rainfall_period?: string | null;
}


export interface TrafficData {
  current_speed_kmh?: number | null;
  free_flow_speed_kmh?: number | null;
  current_travel_time_seconds?: number | null;
  free_flow_travel_time_seconds?: number | null;
  confidence?: number | null;
  road_closed?: boolean;
  source?: string;
}
export interface PollutantMeasurement {
  parameter: string;
  value: number | null;
  unit: string;
  timestamp?: string | null;
  source?: string;
}

export interface EnvironmentalAirQuality {
  aqi?: {
    value: number | null;
    category?: string;
    dominant_pollutant?: string;
    source?: string;
  } | null;
  pollutants?: PollutantMeasurement[];
}

export interface EnvironmentalData {
  location: {
    latitude: number;
    longitude: number;
  };
  weather: WeatherData | null;
  traffic: TrafficData | null;
  sources_available: {
    air_quality: boolean;
    weather: boolean;
    traffic: boolean;
  };
  warnings: string[];
  retrieved_at: string;
  air_quality?: EnvironmentalAirQuality | null;
}

export interface WeatherTrendPoint {
  timestamp: string;
  time: string;
  temperature_c: number | null;
  humidity_percent: number | null;
  feels_like_c?: number | null;
  wind_speed_mps?: number | null;
  condition?: string;
}

export interface WeatherTrendResponse {
  city: string;
  past_source: "live" | "historical";
  future_source: "live" | "unavailable";
  past: WeatherTrendPoint[];
  future: WeatherTrendPoint[];
}

// User and profile types

export interface HealthProfile {
  has_asthma: boolean;
  is_elderly: boolean;
  is_child: boolean;
  alert_threshold: number;
  alert_enabled: boolean;
  notify_push: boolean;
  notify_email: boolean;
}

export interface HealthProfilePayload {
  has_asthma: boolean;
  is_elderly: boolean;
  is_child: boolean;
  alert_threshold?: number | null;
  alert_enabled: boolean;
  notify_push: boolean;
  notify_email: boolean;
}

export interface User {
  id: number;
  name: string;
  email: string;
  created_at: string;
  profile: HealthProfile;
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
  profile?: HealthProfilePayload;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface PasswordChangePayload {
  current_password: string;
  new_password: string;
}

// Forecast types

export interface HealthAdvice {
  category: string;
  color: string;
  health_message: string;
  sensitive_message: string;
  recommended_actions: string[];
  outdoor_activity: "unrestricted" | "moderate" | "limit" | "avoid";
  is_unhealthy_for_all: boolean;
}

export interface PredictionInterval {
  predicted: number;
  lower_90: number;
  upper_90: number;
  method: "empirical" | "heuristic";
  coverage_level: number;
}

export interface ForecastHorizon {
  horizon_hours: number;
  forecast_timestamp?: string;
  lstm: number;
  gru: number;
  persistence: number;
  health_advice?: HealthAdvice;
  prediction_interval?: PredictionInterval;
}

export interface ForecastResponse {
  city: string;
  status: string;
  data_source: "live" | "historical_dataset" | string;
  last_observation: string;
  latest_dataset_observation: string | null;
  using_older_window: boolean;
  latest_estimated_aqi: number;
  forecasts: ForecastHorizon[];
  warning: string;
}

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://localhost:8000/api",
  timeout: 30000,
});

// Existing API functions

export const getHealth = () =>
  api.get<{ status: string }>("/health");

export const sendLocation = (payload: LocationPayload) =>
  api.post("/location", payload);

export const getCurrentAirQuality = (lat: number, lon: number) =>
  api.get("/air-quality/current", { params: { lat, lon } });

export const getCities = () =>
  api.get<City[]>("/dashboard/cities");

export const getOverview = (city: string) =>
  api.get("/dashboard/overview", { params: { city } });

export const getCurrentEnvironmentalData = (lat: number, lon: number) =>
  api.get<EnvironmentalData>("/environmental/current", {
    params: { lat, lon },
  });

export const getWeatherTrend = (city: string, hours: number = 24) =>
  api.get<WeatherTrendResponse>("/trends/weather", { params: { city, hours } });

// User API functions

export const registerUser = (payload: RegisterPayload) =>
  api.post<User>("/users/register", payload);

export const loginUser = (payload: LoginPayload) =>
  api.post<User>("/users/login", payload);

export const getUser = (userId: number) =>
  api.get<User>(`/users/${userId}`);

export const updateUserName = (
  userId: number,
  name: string,
) =>
  api.put<User>(`/users/${userId}`, { name });

export const changeUserPassword = (
  userId: number,
  payload: PasswordChangePayload,
) =>
  api.put<{ message: string }>(
    `/users/${userId}/password`,
    payload,
  );

export const getUserProfile = (userId: number) =>
  api.get<HealthProfile>(`/users/${userId}/profile`);

export const updateUserProfile = (
  userId: number,
  payload: HealthProfilePayload,
) =>
  api.put<HealthProfile>(`/users/${userId}/profile`, payload);

// Forecast API

export const getCityForecast = (city: string) =>
  api.get<ForecastResponse>(`/forecast/${encodeURIComponent(city)}`);

// ── Spatial interpolation types ───────────────────────────────────────────

export interface StationPoint {
  station_id: string;
  station_name: string;
  latitude: number;
  longitude: number;
  distance_km: number;
  value: number;
  source: string;
}

export interface InterpolatedAQIResponse {
  latitude: number;
  longitude: number;
  method: string;
  estimated_aqi: number | null;
  aqi_category: string | null;
  variance: number | null;
  stations_used: number;
  nearest_station_km: number | null;
  is_covered: boolean;
  stations: StationPoint[];
  warning: string | null;
}

export interface MethodResult {
  method: string;
  estimated_value: number | null;
  variance: number | null;
  stations_used: number;
  nearest_station_km: number | null;
  is_covered: boolean;
  warning: string | null;
}

export interface ComparisonResponse {
  latitude: number;
  longitude: number;
  reference_aqi: number | null;
  idw: MethodResult;
  kriging: MethodResult;
  idw_error: number | null;
  kriging_error: number | null;
  better_method: "idw" | "kriging" | "tie" | null;
  stations: StationPoint[];
}

export interface HeatmapPoint {
  lat: number;
  lon: number;
  aqi: number | null;
  is_covered: boolean;
}

export interface HeatmapResponse {
  city: string;
  method: string;
  grid_rows: number;
  grid_cols: number;
  stations_used: number;
  grid: HeatmapPoint[];
  warning: string | null;
}

// ── Spatial interpolation API calls ──────────────────────────────────────

export const getInterpolatedAQI = (
  lat: number,
  lon: number,
  method: "idw" | "kriging" = "idw",
) =>
  api.get<InterpolatedAQIResponse>("/air-quality/interpolated", {
    params: { lat, lon, method },
  });

export const compareInterpolationMethods = (
  lat: number,
  lon: number,
  referenceAqi?: number,
) =>
  api.get<ComparisonResponse>("/air-quality/compare-methods", {
    params: { lat, lon, ...(referenceAqi != null ? { reference_aqi: referenceAqi } : {}) },
  });

export const getCityHeatmap = (
  city: string,
  method: "idw" | "kriging" = "idw",
) =>
  api.get<HeatmapResponse>(`/air-quality/heatmap/${encodeURIComponent(city)}`, {
    params: { method },
  });

// ── Route pollution types ─────────────────────────────────────────────────

export interface RouteRequest {
  // Accept place names (preferred) or raw coordinates
  from_place?: string;
  to_place?: string;
  from_lat?: number;
  from_lon?: number;
  to_lat?: number;
  to_lon?: number;
  from_label?: string;
  to_label?: string;
}

export interface RouteSegment {
  segment_index: number;
  lat: number;
  lon: number;
  estimated_aqi: number;
  time_seconds: number;
  exposure_aqi_hours: number;
  is_covered: boolean;
  aqi_source: string;
}

export interface RouteWaypoint {
  lat: number;
  lon: number;
}

export interface AnalysedRoute {
  label: string;
  distance_m: number;
  duration_s: number;
  avg_aqi: number | null;
  total_exposure: number;
  uncovered_pct: number;
  segments: RouteSegment[];
  waypoints: RouteWaypoint[];
  warnings: string[];
}

export interface RouteSummary {
  label: string;
  distance_km: number;
  duration_min: number;
  avg_aqi: number | null;
  total_exposure: number;
  uncovered_pct: number;
  is_recommended: boolean;
  warnings: string[];
}

export interface RouteResponse {
  from_lat: number;
  from_lon: number;
  to_lat: number;
  to_lon: number;
  from_label: string | null;
  to_label: string | null;
  routes: AnalysedRoute[];
  comparison: RouteSummary[];
  recommended_label: string;
  recommended_reason: string;
}

// ── Route pollution API calls ──────────────────────────────────────────────

export interface GeocodeResponse {
  lat: number;
  lon: number;
  formatted_address: string;
}

export const geocodePlace = (place: string) =>
  api.get<GeocodeResponse>("/route/geocode", { params: { place } });

export const estimateRoutePollution = (payload: RouteRequest) =>
  api.post<RouteResponse>("/route/pollution-estimate", payload);

// ── Milestone 3: Alerts ───────────────────────────────────────────────────

export interface AlertCheckRequest {
  lat: number;
  lon: number;
  user_id?: number;
}

export interface AlertCheckResponse {
  aqi: number;
  category: string;
  threshold: number;
  alert_triggered: boolean;
  alert_level: "none" | "warning" | "danger";
  health_message: string;
  sensitive_message: string;
  recommended_actions: string[];
  outdoor_activity: string;
  color: string;
  short_advice: string;
}

export interface FCMTokenRequest {
  user_id: number;
  token: string;
}

export const checkAqiAlert = (payload: AlertCheckRequest) =>
  api.post<AlertCheckResponse>("/alerts/check", payload);

export const saveFCMToken = (payload: FCMTokenRequest) =>
  api.post("/alerts/fcm-token", payload);

export const getAlertInbox = (userId: number, unreadOnly = false) =>
  api.get(`/alerts/inbox/${userId}`, { params: { unread_only: unreadOnly } });

export const markAlertsRead = (userId: number, alertIds: string[]) =>
  api.post("/alerts/mark-read", { user_id: userId, alert_ids: alertIds });

export const clearAlertInbox = (userId: number) =>
  api.delete(`/alerts/inbox/${userId}`);

// ── Milestone 3: Trends ───────────────────────────────────────────────────

export interface TrendPoint {
  time: string;
  timestamp: string;
  aqi: number;
}

export interface TrendResponse {
  city: string;
  source: "live" | "historical" | string;
  hours: number;
  data: TrendPoint[];
}

export const getCityTrend = (city: string, hours: number = 24) =>
  api.get<TrendResponse>("/trends/history", { params: { city, hours } });

// ── Milestone 3: Advisory ─────────────────────────────────────────────────

export interface TravelAdvice {
  can_travel: boolean;
  recommendation: string;
  best_time: string;
  route_tip: string;
}

export interface ActivityAdvice {
  outdoor_ok: boolean;
  activity_level: "unrestricted" | "light_only" | "indoors";
  specific_advice: string;
}

export interface AdvisoryResponse {
  aqi: number;
  category: string;
  color: string;
  user_threshold: number;
  alert_triggered: boolean;
  general_advice: string;
  sensitive_advice: string | null;
  travel: TravelAdvice;
  activity: ActivityAdvice;
  protective_measures: string[];
  is_personalised: boolean;
}

export interface AdvisoryRequest {
  aqi: number;
  user_id?: number;
  has_asthma?: boolean;
  is_elderly?: boolean;
  is_child?: boolean;
  custom_threshold?: number;
}

export const getPersonalisedAdvisory = (payload: AdvisoryRequest) =>
  api.post<AdvisoryResponse>("/advisory/personalised", payload);

export const getProfileSummary = (userId: number) =>
  api.get(`/advisory/profile-summary/${userId}`);

export default api;
