import { redirect } from "next/navigation";
import Alert from "@mui/material/Alert";
import { sellerFilters, type SellersPage } from "../../features/admin/admin-types";
import { AdminFrame } from "../../features/admin/components/admin-frame";
import { SellerDashboard } from "../../features/admin/components/seller-dashboard";
import { AdminApiError, adminRequest } from "../../features/admin/services/admin-api";
import { readAdminSession } from "../../features/admin/services/admin-session";

const pageSize = 20;

type SearchParams = { status?: string | string[]; page?: string | string[] };

export default async function AdminPage({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const token = await readAdminSession();
  if (!token) redirect("/admin/login");

  const params = await searchParams;
  const status = sellerFilters.find((candidate) => candidate === params.status) ?? "operational";
  const pageParam = typeof params.page === "string" ? Number(params.page) : 1;
  const page = Number.isInteger(pageParam) && pageParam >= 1 && pageParam <= 100_000_000 ? pageParam : 1;
  const query = new URLSearchParams({
    status, limit: String(pageSize), offset: String((page - 1) * pageSize),
  });

  let data: SellersPage;
  try {
    data = await adminRequest<SellersPage>(`sellers?${query}`, { token });
  } catch (error) {
    if (error instanceof AdminApiError && error.status === 401) redirect("/admin/login");
    return (
      <AdminFrame>
        <Alert severity="error">Não foi possível carregar os vendedores. Atualize a página para tentar novamente.</Alert>
      </AdminFrame>
    );
  }

  const lastPage = Math.max(1, Math.ceil(data.total / pageSize));
  if (page > lastPage) redirect(`/admin?status=${status}&page=${lastPage}`);

  return (
    <AdminFrame email={data.admin_email}>
      <SellerDashboard key={status} items={data.items} total={data.total} status={status} page={page} lastPage={lastPage} />
    </AdminFrame>
  );
}
