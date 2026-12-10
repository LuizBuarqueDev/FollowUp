export const sellerFilters = ["operational", "active", "disabled", "archived"] as const;
export type SellerFilter = (typeof sellerFilters)[number];
export type SellerStatus = Exclude<SellerFilter, "operational">;

export type Seller = {
  id: string;
  name: string;
  username: string;
  has_password: boolean;
  phone_e164: string | null;
  status: SellerStatus;
  created_at: string;
  connection_status: "idle" | "awaiting_scan" | "connected" | "disconnected" | "error";
};

export type SellersPage = {
  admin_email: string;
  items: Seller[];
  total: number;
};

export type ActionState = { message?: string };
