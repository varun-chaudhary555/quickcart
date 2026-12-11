import { useState } from "react";
import { api, rupees } from "../api";
import { Table } from "../ui";

export default function Cart({ cart, setCart, user }) {
  const [address, setAddress] = useState("");
  const [method, setMethod] = useState("cod");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const total = cart.reduce((sum, i) => sum + i.price_paise * i.quantity, 0);
  const change = (id, delta) =>
    setCart(cart.map((i) => (i.id === id ? { ...i, quantity: Math.min(i.quantity + delta, 50) } : i))
      .filter((i) => i.quantity > 0));

  async function checkout(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/api/orders", {
        method: "POST",
        body: { items: cart.map((i) => ({ product_id: i.id, quantity: i.quantity })), address, payment_method: method },
      });
      setCart([]);
      location.hash = "orders";
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!cart.length) return <><h1>Cart</h1><p>Your cart is empty. <a href="#shop">Browse products</a></p></>;
  return (
    <>
      <h1>Cart and checkout</h1>
      <Table head={["Product", "Seller", "Price", "Quantity", "Total"]}>
        {cart.map((i) => (
          <tr key={i.id}>
            <td>{i.name}</td><td>{i.vendor}</td><td>{rupees(i.price_paise)}</td>
            <td>
              <button className="ghost" onClick={() => change(i.id, -1)}>−</button> {i.quantity}{" "}
              <button className="ghost" onClick={() => change(i.id, 1)}>+</button>
            </td>
            <td>{rupees(i.price_paise * i.quantity)}</td>
          </tr>
        ))}
      </Table>
      <h2>Total {rupees(total)}</h2>
      {user?.role === "customer" ? (
        <form className="card form" onSubmit={checkout}>
          <label>Delivery address
            <textarea required minLength={10} value={address} onChange={(e) => setAddress(e.target.value)} />
          </label>
          <label>Payment
            <select value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value="cod">Cash on delivery</option>
              <option value="mock_online">Online (demo, no real money)</option>
            </select>
          </label>
          {error && <p className="error">{error}</p>}
          <button disabled={busy}>{busy ? "Placing order…" : "Place order"}</button>
        </form>
      ) : (
        <p><a href="#login">Log in as a customer</a> to place the order.</p>
      )}
    </>
  );
}
