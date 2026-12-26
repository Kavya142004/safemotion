import {
  Bell,
  Brain,
  Cctv,
  LayoutDashboard,
  ScanEye,
  ScrollText,
  Settings,
  TriangleAlert,
  Users,
  type LucideIcon,
} from "lucide-react";

export const roles = ["supervisor", "officer", "admin"];

type NavigationItem = {
  to: string;
  label: string;
  icon: LucideIcon;
  roles?: string[];
};

export const navigation: NavigationItem[] = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard },
  { to: "/app/watch", label: "Watch", icon: ScanEye },
  { to: "/app/incidents", label: "Incidents", icon: TriangleAlert },
  { to: "/app/cameras", label: "Cameras and rules", icon: Cctv },
  { to: "/app/model", label: "How good is it?", icon: Brain },
  { to: "/app/users", label: "Users", icon: Users, roles: ["admin"] },
  { to: "/app/audit", label: "Audit log", icon: ScrollText, roles: ["admin"] },
  { to: "/app/notifications", label: "Notifications", icon: Bell },
  { to: "/app/settings", label: "Settings", icon: Settings },
];
