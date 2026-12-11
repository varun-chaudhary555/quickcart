import { rupees } from "../api";
import { Status, useApi } from "../ui";

export function OrderCard({ order, children }) {
  return (
    <article className="card">
      <h3>Order #{order.id} · {rupees(order.total_paise)}</h3>
      <p className="muted small">
        {new Date(order.created_at).toLocaleString("en-IN")} · {order.customer} · {order.address}
        <br />Payment: {order.payment.method === "cod" ? "Cash on delivery" : "Online (demo)"}, {order.payment.status}
      </p>
      {order.vendor_orders.map((v) => (
        <div className="offer" key={v.id}>
          <div>
            <strong>{v.vendor}</strong> <span className="badge">{v.status}</span>
            {v.items.map((i) => <div key={i.name} className="small">{i.quantity} × {i.name}</div>)}
          </div>
          <strong>{rupees(v.subtotal_paise)}</strong>
        </div>
      ))}
      {children}
    </article>
  );
}

export default function Orders() {
  const { data, error } = useApi("/api/orders");
  return (
    <>
      <h1>Order history</h1>
      <Status error={error} data={data} empty="No orders yet." />
      <div className="grid wide">{data?.map((o) => <OrderCard key={o.id} order={o} />)}</div>
    </>
  );
}
