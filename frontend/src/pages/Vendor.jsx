import { useState } from "react";
import { api, rupees } from "../api";
import { Status, Table, useApi } from "../ui";
import { OrderCard } from "./Orders";

const NEXT = { placed: ["accepted", "cancelled"], accepted: ["packed", "cancelled"], packed: ["shipped"], shipped: ["delivered"] };
const EMPTY = { name: "", category_id: "", price: "", quantity: "", description: "", image_url: "" };

function Products() {
  const { data, error, reload } = useApi("/api/vendor/products");
  const categories = useApi("/api/categories").data || [];
  const [form, setForm] = useState(EMPTY);
  const [editing, setEditing] = useState(null);
  const [message, setMessage] = useState("");
  const field = (key, props) => (
    <input {...props} placeholder={props.placeholder} value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} />
  );
  const reset = () => { setForm(EMPTY); setEditing(null); };

  async function run(action) {
    setMessage("");
    try { await action(); await reload(); } catch (e) { setMessage(e.message); }
  }
  const save = (e) => {
    e.preventDefault();
    run(async () => {
      await api(editing ? `/api/vendor/products/${editing}` : "/api/vendor/products", {
        method: editing ? "PUT" : "POST",
        body: { ...form, category_id: Number(form.category_id), price: Number(form.price), quantity: Number(form.quantity) },
      });
      reset();
    });
  };
  const edit = (p) => {
    setEditing(p.id);
    setForm({ name: p.name, category_id: p.category_id, price: p.price_paise / 100, quantity: p.quantity, description: p.description, image_url: p.image_url });
  };

  return (
    <>
      <h2>{editing ? "Edit product" : "Add product"}</h2>
      <form className="filters" onSubmit={save}>
        {field("name", { placeholder: "Name", required: true, minLength: 2 })}
        <select required value={form.category_id} onChange={(e) => setForm({ ...form, category_id: e.target.value })}>
          <option value="">Category</option>
          {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        {field("price", { placeholder: "Price ₹", type: "number", step: "0.01", min: "0.01", required: true })}
        {field("quantity", { placeholder: "Stock", type: "number", min: "0", required: true })}
        {field("description", { placeholder: "Description" })}
        {field("image_url", { placeholder: "Image URL (optional)" })}
        <button>{editing ? "Save" : "Add"}</button>
        {editing && <button type="button" className="ghost" onClick={reset}>Cancel</button>}
      </form>
      {message && <p className="error">{message}</p>}
      <Status error={error} data={data} empty="No products yet." />
      <Table head={["Product", "Category", "Price", "Stock", ""]}>
        {data?.map((p) => (
          <tr key={p.id}>
            <td>{p.name}</td><td>{p.category}</td><td>{rupees(p.price_paise)}</td><td>{p.quantity}</td>
            <td>
              <button className="ghost" onClick={() => edit(p)}>Edit</button>{" "}
              <button className="ghost" onClick={() => confirm(`Delete ${p.name}?`) && run(() => api(`/api/vendor/products/${p.id}`, { method: "DELETE" }))}>Delete</button>
            </td>
          </tr>
        ))}
      </Table>
    </>
  );
}

function VendorOrders() {
  const { data, error, reload } = useApi("/api/vendor/orders");
  const earnings = useApi("/api/vendor/earnings");
  const [message, setMessage] = useState("");
  const move = (id, status) =>
    api(`/api/vendor/orders/${id}`, { method: "PATCH", body: { status } })
      .then(() => setMessage(""), (e) => setMessage(e.message))
      .finally(() => { reload(); earnings.reload(); });
  const e = earnings.data;
  return (
    <>
      {e && <p className="card">Sales {rupees(e.sales_paise)} · Commission {rupees(e.commission_paise)} · Pending payout {rupees(e.pending_paise)} · Settled {rupees(e.settled_paise)}</p>}
      <h2>Customer orders</h2>
      {message && <p className="error">{message}</p>}
      <Status error={error} data={data} empty="No orders yet." />
      <div className="grid wide">
        {data?.map((o) => (
          // a vendor only receives their own part of the order
          <OrderCard key={o.vendor_order_id} order={{ ...o, total_paise: o.vendor_orders[0].subtotal_paise }}>
            {(NEXT[o.vendor_orders[0].status] || []).map((s) => (
              <button key={s} className={s === "cancelled" ? "ghost" : ""} onClick={() => move(o.vendor_order_id, s)}>Mark {s}</button>
            ))}
          </OrderCard>
        ))}
      </div>
    </>
  );
}

export default function Vendor({ user }) {
  if (user.vendor_status !== "approved")
    return <><h1>{user.shop_name}</h1><p>Your vendor registration is <strong>{user.vendor_status}</strong>. You can sell after admin approval.</p></>;
  return <><h1>{user.shop_name}</h1><Products /><VendorOrders /></>;
}
