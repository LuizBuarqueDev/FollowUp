export const sellerFilters = ["operational", "active", "disabled", "archived"] as const;
export type SellerFilter = (typeof sellerFilters)[number];
export type SellerStatus = Exclude<SellerFilter, "operational">;

export type Seller = {
  id: string;
  name: string;
  has_password: boolean;
  phone_e164: string | null;
  status: SellerStatus;
  created_at: string;
  created_by_admin_id?: string | null;
  created_by_admin_email?: string | null;
  connection_status: "idle" | "awaiting_scan" | "connected" | "disconnected" | "error";
};

export type SellersPage = {
  admin_email: string;
  items: Seller[];
  total: number;
};

export type ActionState = { message?: string };
