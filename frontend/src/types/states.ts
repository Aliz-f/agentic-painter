export type StateTone = "info" | "warning" | "error" | "success";
export type StateActionVariant = "primary" | "secondary" | "disabled";

export interface StateFixture {
  id:
    | "empty"
    | "loading"
    | "missing-configuration"
    | "queued"
    | "reconnecting"
    | "conflict"
    | "critic-approved"
    | "round-cap"
    | "interrupted"
    | "failed"
    | "read-error"
    | "integrity-failure"
    | "export-unavailable";
  title: string;
  tone: StateTone;
  message: string;
  description: string;
  actionLabel: string;
  actionVariant: StateActionVariant;
  actionHref?: string;
}
