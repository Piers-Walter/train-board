import type { Service } from "../types";

interface Props {
  service: Service;
}

function statusLabel(service: Service): { text: string; tone: string } {
  if (service.is_cancelled) return { text: "Cancelled", tone: "cancelled" };
  if (service.delay_minutes === 0) return { text: "On time", tone: "on-time" };
  if (service.delay_minutes < 0) {
    return { text: `${service.delay_minutes} min`, tone: "early" };
  }
  if (service.delay_minutes <= 5) {
    return { text: `+${service.delay_minutes} min`, tone: "delayed-minor" };
  }
  return { text: `+${service.delay_minutes} min`, tone: "delayed-major" };
}

export function ServiceRow({ service }: Props) {
  const status = statusLabel(service);
  const journey = service.journey_minutes;
  const stops = service.calling_points_count;

  return (
    <div className={`service-row ${service.is_cancelled ? "cancelled" : ""}`}>
      <div className="row-main">
        <span className="scheduled">{service.scheduled}</span>
        <span className={`status status-${status.tone}`}>{status.text}</span>
        <span className="destination">{service.destination_name}</span>
        {service.platform && (
          <span className="platform">Plat {service.platform}</span>
        )}
      </div>
      <div className="row-sub">
        {journey != null && <span>{journey} min</span>}
        {journey != null && stops != null && <span> · </span>}
        {stops != null && <span>{stops} stops</span>}
        {service.is_cancelled && service.cancel_reason && (
          <span className="cancel-reason"> · {service.cancel_reason}</span>
        )}
      </div>
    </div>
  );
}
