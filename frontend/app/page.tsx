"use client";

import { useCallback, useEffect, useState } from "react";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

type Customer = {
  id: string;
  name: string;
  email: string;
  phone: string | null;
  company: string | null;
  segment: string;
  status: string;
  total_orders: number;
  total_spent: string;
};

type Sale = {
  id: string;
  customer_id: string;
  order_number: string;
  product_name: string;
  category: string;
  quantity: number;
  unit_price: string;
  total_amount: string;
  currency: string;
  status: string;
  sale_date: string;
};

type Analytics = {
  total_revenue: string;
  total_orders: number;
  completed_orders: number;
  pending_orders: number;
  refunded_orders: number;
  average_order_value: string;
  revenue_by_category: Record<string, string>;
  orders_by_status: Record<string, number>;
};

type CustomerFinding = {
  customer_id: string;
  name: string;
  email: string;
  company: string | null;
  status: string;
  total_spent: string;
  reasons: string[];
  recommended_action: string;
};

type McpCatalog = {
  server: {
    name: string;
    title: string;
    version: string;
    description: string;
    http_endpoint: string;
    stdio_command: string;
  };
  tools: { name: string; description: string }[];
  resources: { uri: string; name: string; description: string }[];
  prompts: { name: string; description: string }[];
};

type Tab = "overview" | "customers" | "sales" | "mcp";

export default function Home() {
  const [tab, setTab] = useState<Tab>("overview");
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [sales, setSales] = useState<Sale[]>([]);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [findings, setFindings] = useState<CustomerFinding[]>([]);
  const [catalog, setCatalog] = useState<McpCatalog | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [newCustomer, setNewCustomer] = useState({
    name: "",
    email: "",
    company: "",
    segment: "smb",
  });

  const [newSale, setNewSale] = useState({
    customer_id: "",
    product_name: "",
    category: "software",
    quantity: 1,
    unit_price: "299.00",
    status: "completed",
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [custRes, salesRes, analyticsRes, findingsRes, catalogRes] =
        await Promise.all([
          fetch(`${API_BASE}/customers`),
          fetch(`${API_BASE}/sales`),
          fetch(`${API_BASE}/sales/analytics`),
          fetch(`${API_BASE}/customers/needing-action`),
          fetch(`${API_BASE}/mcp/catalog`),
        ]);

      if (!custRes.ok) {
        throw new Error(`Backend returned ${custRes.status}`);
      }

      const [custData, salesData, analyticsData, findingsData, catalogData] =
        await Promise.all([
          custRes.json(),
          salesRes.json(),
          analyticsRes.json(),
          findingsRes.json(),
          catalogRes.json(),
        ]);

      setCustomers(custData);
      setSales(salesData);
      setAnalytics(analyticsData);
      setFindings(findingsData);
      setCatalog(catalogData);
      if (custData.length > 0) {
        setNewSale((prev) =>
          prev.customer_id ? prev : { ...prev, customer_id: custData[0].id }
        );
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? `Unable to reach backend API (${err.message}). Start FastAPI on port 8000.`
          : "Unable to load data."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleSeedDemo() {
    setNotice(null);
    const res = await fetch(`${API_BASE}/seed-demo-data`, { method: "POST" });
    const data = await res.json();
    setNotice(
      `Seed complete: ${data.customers_created} customers, ${data.sales_created} sales added.`
    );
    await loadData();
  }

  async function handleCreateCustomer(e: React.FormEvent) {
    e.preventDefault();
    setNotice(null);
    const res = await fetch(`${API_BASE}/customers`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(newCustomer),
    });
    if (res.ok) {
      setNewCustomer({ name: "", email: "", company: "", segment: "smb" });
      setNotice("Customer created.");
      await loadData();
    } else {
      const err = await res.json();
      setError(err.detail || "Failed to create customer.");
    }
  }

  async function handleCreateSale(e: React.FormEvent) {
    e.preventDefault();
    setNotice(null);
    const res = await fetch(`${API_BASE}/sales`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...newSale,
        quantity: Number(newSale.quantity),
        unit_price: Number(newSale.unit_price),
      }),
    });
    if (res.ok) {
      setNewSale((prev) => ({
        ...prev,
        product_name: "",
        quantity: 1,
        unit_price: "299.00",
      }));
      setNotice("Sale recorded.");
      await loadData();
    } else {
      const err = await res.json();
      setError(err.detail || "Failed to record sale.");
    }
  }

  async function handleQuickAction(finding: CustomerFinding) {
    setNotice(null);
    const res = await fetch(
      `${API_BASE}/customers/${finding.customer_id}/actions`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          customer_id: finding.customer_id,
          action_type: finding.recommended_action,
          summary: `Triggered ${finding.recommended_action} from dashboard (${finding.reasons.join("; ")})`,
          performed_by: "dashboard-operator",
        }),
      }
    );
    if (res.ok) {
      setNotice(
        `Logged '${finding.recommended_action}' for ${finding.name}.`
      );
      await loadData();
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/70 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-white">
              MCP Platform — Customer &amp; Sales Control Center
            </h1>
            <p className="text-xs text-slate-400">
              FastAPI + PostgreSQL + Model Context Protocol (HTTP &amp; stdio)
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleSeedDemo}
              className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-500"
            >
              Seed Demo Data
            </button>
            <button
              onClick={() => void loadData()}
              className="rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
            >
              Refresh
            </button>
          </div>
        </div>
        <nav className="mx-auto flex max-w-6xl gap-1 px-6">
          {(
            [
              ["overview", "Overview & Actions"],
              ["customers", `Customers (${customers.length})`],
              ["sales", `Sales (${sales.length})`],
              ["mcp", `MCP Server (${catalog?.tools.length ?? 0} tools)`],
            ] as [Tab, string][]
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`border-b-2 px-4 py-2.5 text-sm font-medium transition ${
                tab === id
                  ? "border-indigo-400 text-white"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-6 py-8">
        {error && (
          <div className="rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-200">
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-lg border border-emerald-500/40 bg-emerald-950/50 px-4 py-3 text-sm text-emerald-200">
            {notice}
          </div>
        )}

        {loading && !analytics ? (
          <p className="text-sm text-slate-400">Loading platform data...</p>
        ) : null}

        {tab === "overview" && analytics && (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
                <p className="text-xs uppercase tracking-wider text-slate-400">
                  Total Revenue
                </p>
                <p className="mt-2 text-2xl font-semibold text-white">
                  ${Number(analytics.total_revenue).toLocaleString()}
                </p>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
                <p className="text-xs uppercase tracking-wider text-slate-400">
                  Orders (Completed / Total)
                </p>
                <p className="mt-2 text-2xl font-semibold text-white">
                  {analytics.completed_orders} / {analytics.total_orders}
                </p>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
                <p className="text-xs uppercase tracking-wider text-slate-400">
                  Avg Order Value
                </p>
                <p className="mt-2 text-2xl font-semibold text-white">
                  ${Number(analytics.average_order_value).toLocaleString()}
                </p>
              </div>
              <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
                <p className="text-xs uppercase tracking-wider text-slate-400">
                  Accounts Needing Action
                </p>
                <p className="mt-2 text-2xl font-semibold text-amber-400">
                  {findings.length}
                </p>
              </div>
            </div>

            <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">
              <h2 className="text-base font-semibold text-white">
                Proactive Checks: Customers Needing Follow-Up Action
              </h2>
              <p className="mt-1 text-xs text-slate-400">
                Powered by the same service used by the MCP tool{" "}
                <code className="text-indigo-300">
                  find_customers_needing_action
                </code>
                .
              </p>

              {findings.length === 0 ? (
                <p className="mt-4 text-sm text-slate-400">
                  No customers currently flagged. Seed demo data or add sales to
                  test.
                </p>
              ) : (
                <div className="mt-4 space-y-3">
                  {findings.map((f) => (
                    <div
                      key={f.customer_id}
                      className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-slate-800 bg-slate-950/60 p-4"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-white">
                            {f.name}
                          </span>
                          <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
                            {f.company || f.email}
                          </span>
                          <span className="rounded bg-amber-500/20 px-2 py-0.5 text-xs text-amber-300">
                            {f.status}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-slate-400">
                          {f.reasons.join(" • ")}
                        </p>
                      </div>
                      <button
                        onClick={() => void handleQuickAction(f)}
                        className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-500"
                      >
                        Run {f.recommended_action}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>
        )}

        {tab === "customers" && (
          <div className="grid gap-6 lg:grid-cols-3">
            <form
              onSubmit={handleCreateCustomer}
              className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-5"
            >
              <h2 className="text-base font-semibold text-white">
                Add Customer
              </h2>
              <input
                required
                placeholder="Full name"
                value={newCustomer.name}
                onChange={(e) =>
                  setNewCustomer({ ...newCustomer, name: e.target.value })
                }
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                required
                type="email"
                placeholder="Email"
                value={newCustomer.email}
                onChange={(e) =>
                  setNewCustomer({ ...newCustomer, email: e.target.value })
                }
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <input
                placeholder="Company"
                value={newCustomer.company}
                onChange={(e) =>
                  setNewCustomer({ ...newCustomer, company: e.target.value })
                }
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <select
                value={newCustomer.segment}
                onChange={(e) =>
                  setNewCustomer({ ...newCustomer, segment: e.target.value })
                }
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="enterprise">Enterprise</option>
                <option value="mid_market">Mid-Market</option>
                <option value="smb">SMB</option>
                <option value="starter">Starter</option>
              </select>
              <button
                type="submit"
                className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-medium text-white hover:bg-indigo-500"
              >
                Create Customer
              </button>
            </form>

            <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900 lg:col-span-2">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-3">Customer</th>
                    <th className="px-4 py-3">Segment</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Orders</th>
                    <th className="px-4 py-3 text-right">Total Spent</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {customers.map((c) => (
                    <tr key={c.id}>
                      <td className="px-4 py-3">
                        <div className="font-medium text-white">{c.name}</div>
                        <div className="text-xs text-slate-400">
                          {c.company ? `${c.company} • ` : ""}
                          {c.email}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-slate-300">{c.segment}</td>
                      <td className="px-4 py-3">
                        <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-200">
                          {c.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right text-slate-300">
                        {c.total_orders}
                      </td>
                      <td className="px-4 py-3 text-right font-medium text-white">
                        ${Number(c.total_spent).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "sales" && (
          <div className="grid gap-6 lg:grid-cols-3">
            <form
              onSubmit={handleCreateSale}
              className="space-y-4 rounded-xl border border-slate-800 bg-slate-900 p-5"
            >
              <h2 className="text-base font-semibold text-white">
                Record Sale
              </h2>
              <select
                required
                value={newSale.customer_id}
                onChange={(e) =>
                  setNewSale({ ...newSale, customer_id: e.target.value })
                }
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="">Select customer...</option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.email})
                  </option>
                ))}
              </select>
              <input
                required
                placeholder="Product name"
                value={newSale.product_name}
                onChange={(e) =>
                  setNewSale({ ...newSale, product_name: e.target.value })
                }
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  type="number"
                  min={1}
                  placeholder="Qty"
                  value={newSale.quantity}
                  onChange={(e) =>
                    setNewSale({
                      ...newSale,
                      quantity: Number(e.target.value),
                    })
                  }
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
                <input
                  required
                  type="number"
                  step="0.01"
                  min="0.01"
                  placeholder="Unit Price"
                  value={newSale.unit_price}
                  onChange={(e) =>
                    setNewSale({ ...newSale, unit_price: e.target.value })
                  }
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <select
                value={newSale.status}
                onChange={(e) =>
                  setNewSale({ ...newSale, status: e.target.value })
                }
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              >
                <option value="completed">Completed</option>
                <option value="pending">Pending</option>
                <option value="refunded">Refunded</option>
              </select>
              <button
                type="submit"
                className="w-full rounded-lg bg-indigo-600 py-2 text-sm font-medium text-white hover:bg-indigo-500"
              >
                Save Sale
              </button>
            </form>

            <div className="overflow-x-auto rounded-xl border border-slate-800 bg-slate-900 lg:col-span-2">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-3">Order</th>
                    <th className="px-4 py-3">Product</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Qty</th>
                    <th className="px-4 py-3 text-right">Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {sales.map((s) => (
                    <tr key={s.id}>
                      <td className="px-4 py-3 font-mono text-xs text-indigo-300">
                        {s.order_number}
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-white">
                          {s.product_name}
                        </div>
                        <div className="text-xs text-slate-400">
                          {s.category}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-200">
                          {s.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right text-slate-300">
                        {s.quantity}
                      </td>
                      <td className="px-4 py-3 text-right font-medium text-white">
                        ${Number(s.total_amount).toLocaleString()} {s.currency}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "mcp" && catalog && (
          <div className="space-y-6">
            <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">
              <h2 className="text-base font-semibold text-white">
                {catalog.server.title} ({catalog.server.version})
              </h2>
              <p className="mt-1 text-sm text-slate-400">
                {catalog.server.description}
              </p>
              <div className="mt-4 grid gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-slate-800 bg-slate-950 p-4">
                  <p className="text-xs font-medium uppercase text-slate-400">
                    Streamable HTTP Endpoint
                  </p>
                  <code className="mt-1 block text-xs text-indigo-300">
                    http://localhost:8000{catalog.server.http_endpoint}
                  </code>
                </div>
                <div className="rounded-lg border border-slate-800 bg-slate-950 p-4">
                  <p className="text-xs font-medium uppercase text-slate-400">
                    stdio Command (inside backend/)
                  </p>
                  <code className="mt-1 block text-xs text-emerald-300">
                    {catalog.server.stdio_command}
                  </code>
                </div>
              </div>
            </section>

            <section className="rounded-xl border border-slate-800 bg-slate-900 p-6">
              <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
                Registered MCP Tools ({catalog.tools.length})
              </h3>
              <div className="mt-4 grid gap-3 md:grid-cols-2">
                {catalog.tools.map((t) => (
                  <div
                    key={t.name}
                    className="rounded-lg border border-slate-800 bg-slate-950/60 p-4"
                  >
                    <div className="font-mono text-sm font-medium text-indigo-300">
                      {t.name}
                    </div>
                    <p className="mt-1 text-xs text-slate-400">
                      {t.description}
                    </p>
                  </div>
                ))}
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
