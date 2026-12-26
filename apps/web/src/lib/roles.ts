import type { components } from "./api-types";

export type Role = components["schemas"]["Role"];
export type Me = components["schemas"]["Me"];

export const ROLE_HOME: Record<Role, string> = {
  ward_boy: "/ward-boy",
  records_operator: "/records",
  doctor: "/doctor",
  nurse: "/nurse",
  medical_store: "/medical-store",
  patient: "/patient",
  admin: "/admin",
};

/** Folder colours help people recognise a role. The role's name is always written next to it. */
export type TabColour = "yellow" | "pink" | "green" | "plain";

export const ROLE_COLOUR: Record<Role, TabColour> = {
  ward_boy: "yellow",
  records_operator: "yellow",
  doctor: "green",
  nurse: "green",
  medical_store: "pink",
  patient: "pink",
  admin: "plain",
};

/** Where to go after login. */
export function homeFor(me: Me): string {
  return me.active_role ? ROLE_HOME[me.active_role] : "/choose-role";
}
