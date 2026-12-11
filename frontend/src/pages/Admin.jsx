import { useState } from "react";
import { api, rupees } from "../api";
import { Status, Table, useApi } from "../ui";
import { OrderCard } from "./Orders";

export default function Admin() {
  const [tab, setTab] = useState("vendors");
  return (
    <>
      <h1>Admin</h1>
      <div className="filters">
        {["vendors", "products", "categories", "orders", "settlements"].map((t) => (
          <button key={t} className={t === tab ? "" : "ghost"} onClick={() => setTab(t)}>{t[0].toUpperCase() + t.slice(1)}</button>
        ))}
      </div>
      <Section key={tab} tab={tab} />
    </>
  );
}

function Section({ tab }) {
  const path = tab === "categories" ? "/api/categories" : `/api/admin/${tab}`;
  const { data, error, reload } = useApi(path);
  const [message, setMessage] = useState("");
  const [name, setName] = useState("");
  const run = (url, method, body) =>
    api(url, { method, body })
      .then(() => setMessage(""), (e) => setMessage(e.message))
      .finally(reload);
  // quick edit with prompts; the backend validates everything again
  function editProduct(p) {
    const name = prompt("Name", p.name);
    if (name === null) return;
    const price = prompt("Price in ₹", p.price_paise / 100);
    if (price === null) return;
    const quantity = prompt("Stock", p.quantity);
    if (quantity === null) return;
    run(`/api/admin/products/${p.id}`, "PUT", {
      name, price: Number(price), quantity: Number(quantity), category_id: p.category_id,
      description: p.description || "", image_url: p.image_url || "",
    });
  }
  const refresh = () =>
    api("/api/compare/refresh", { method: "POST" }).then(
      (r) => setMessage("Prices refreshed: " + Object.entries(r).map(([k, v]) => `${k} ${v.error || v.updated}`).join(", ")),
      (e) => setMessage(e.message));

  return (
    <>
      {message && <p className="card">{message}</p>}
      <Status error={error} data={data} empty="Nothing here yet." />
      {tab === "vendors" && (
        <>
          <button className="ghost" onClick={refresh}>Refresh comparison prices now</button>
          <Table head={["Shop", "Owner", "Email", "Commission", "Status", ""]}>
            {data?.map((v) => (
              <tr key={v.id}>
                <td>{v.shop_name}</td><td>{v.owner}</td><td>{v.email}</td><td>{v.commission_percent}%</td>
                <td><span className="badge">{v.status}</span></td>
                <td>
                  {v.status !== "approved" && <button onClick={() => run(`/api/admin/vendors/${v.id}`, "PATCH", { status: "approved" })}>Approve</button>}{" "}
                  {v.status !== "rejected" && <button className="ghost" onClick={() => run(`/api/admin/vendors/${v.id}`, "PATCH", { status: "rejected" })}>Reject</button>}
                </td>
              </tr>
            ))}
          </Table>
        </>
      )}
      {tab === "products" && (
        <Table head={["Product", "Vendor", "Category", "Price", "Stock", ""]}>
          {data?.map((p) => (
            <tr key={p.id}>
              <td>{p.name}</td><td>{p.vendor}</td><td>{p.category}</td><td>{rupees(p.price_paise)}</td><td>{p.quantity}</td>
              <td>
                <button className="ghost" onClick={() => editProduct(p)}>Edit</button>{" "}
                <button className="ghost" onClick={() => confirm(`Remove ${p.name}?`) && run(`/api/admin/products/${p.id}`, "DELETE")}>Remove</button>
              </td>
            </tr>
          ))}
        </Table>
      )}
      {tab === "categories" && (
        <>
          <form className="filters" onSubmit={(e) => { e.preventDefault(); run("/api/admin/categories", "POST", { name }); setName(""); }}>
            <input placeholder="New category" required minLength={2} value={name} onChange={(e) => setName(e.target.value)} />
            <button>Add</button>
          </form>
          <Table head={["Category", ""]}>
            {data?.map((c) => (
              <tr key={c.id}>
                <td>{c.name}</td>
                <td>
                  <button className="ghost" onClick={() => { const n = prompt("New name", c.name); if (n) run(`/api/admin/categories/${c.id}`, "PUT", { name: n }); }}>Rename</button>{" "}
                  <button className="ghost" onClick={() => run(`/api/admin/categories/${c.id}`, "DELETE")}>Delete</button>
                </td>
              </tr>
            ))}
          </Table>
        </>
      )}
      {tab === "orders" && <div className="grid wide">{data?.map((o) => <OrderCard key={o.id} order={o} />)}</div>}
      {tab === "settlements" && (
        <Table head={["Order", "Vendor", "Sales", "Commission", "Payout", "Status"]}>
          {data?.map((s) => (
            <tr key={s.id}>
              <td>#{s.order_id}</td><td>{s.vendor}</td><td>{rupees(s.subtotal_paise)}</td>
              <td>{rupees(s.commission_paise)}</td><td>{rupees(s.payout_paise)}</td>
              <td>{s.eligible ? <button onClick={() => run(`/api/admin/settlements/${s.id}`, "POST")}>Settle</button> : <span className="badge">{s.status}</span>}</td>
            </tr>
          ))}
        </Table>
      )}
    </>
  );
}
