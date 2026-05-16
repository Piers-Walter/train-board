export interface Service {
  service_id: string;
  scheduled: string;
  expected: string;
  delay_minutes: number;
  destination_name: string;
  destination_crs: string;
  platform: string | null;
  is_cancelled: boolean;
  cancel_reason: string | null;
  journey_minutes: number | null;
  calling_points_count: number | null;
}

export interface DestinationConfig {
  crs: string;
  name: string;
}

export interface AppConfig {
  origin: DestinationConfig;
  destinations: DestinationConfig[];
}
