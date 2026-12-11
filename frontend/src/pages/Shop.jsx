import { useState } from "react";
import { api, rupees } from "../api";
import { Status, useApi } from "../ui";

export default function Shop({ cart, addToCart }) {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [detail, setDetail] = useState(null);
  const categories = useApi("/api/categories").data || [];
  const { data, error } = useApi(`/api/products?q=${encodeURIComponent(q)}${category && `&category_id=${category}`}`);

  const inCart = (id) => cart.find((i) => i.id === id)?.quantity || 0;
  const AddButton = ({ p }) => (
    <button disabled={inCart(p.id) >= Math.min(p.quantity, 50)} onClick={() => addToCart(p)}>
      {p.quantity === 0 ? "Out of stock" : inCart(p.id) ? `Add more (${inCart(p.id)})` : "Add to cart"}
    </button>
  );

  return (
    <>
      <h1>Marketplace</h1>
      <div className="filters">
        <input className="grow" placeholder="Search products" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </div>
      <Status error={error} data={data} empty="No products found." />
      <div className="grid">
        {data?.map((p) => (
          <article className="card" key={p.id}>
            <button className="link" onClick={() => api(`/api/products/${p.id}`).then(setDetail)}>
              <img className="big" src={p.image_url || "/images/rice.svg"} alt="" />
              <h3>{p.name}</h3>
            </button>
            <span className="muted small">{p.vendor} · {p.category}</span>
            <div className="price">{rupees(p.price_paise)}</div>
            <AddButton p={p} />
          </article>
        ))}
      </div>
      {detail && (
        <div className="overlay" onClick={() => setDetail(null)}>
          <div className="card modal" onClick={(e) => e.stopPropagation()}>
            <img className="big" src={detail.image_url || "/images/rice.svg"} alt="" />
            <h2>{detail.name}</h2>
            <p>{detail.description || "No description."}</p>
            <p className="muted">Sold by {detail.vendor} · {detail.category} · {detail.quantity} in stock</p>
            <div className="price">{rupees(detail.price_paise)}</div>
            <AddButton p={detail} /> <button className="ghost" onClick={() => setDetail(null)}>Close</button>
          </div>
        </div>
      )}
    </>
  );
}
