import { useEffect, useState } from "react";
import { rupees } from "../api";
import { Status, useApi } from "../ui";

export default function Compare() {
  const [text, setText] = useState("");
  const [f, setF] = useState({ q: "", platform: "", min_price: "", max_price: "", sort: "name", in_stock: false });
  const set = (key) => (e) =>
    setF({ ...f, [key]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  // wait until the user stops typing before searching
  useEffect(() => {
    const t = setTimeout(() => setF((old) => ({ ...old, q: text.trim() })), 300);
    return () => clearTimeout(t);
  }, [text]);

  const query = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== "" && v !== false));
  const { data, error } = useApi(`/api/compare?${query}`);
  const platforms = useApi("/api/platforms").data || [];

  return (
    <>
      <h1>Compare grocery prices</h1>
      <p className="muted">Sample data for demonstration. These are not live platform prices.</p>
      <div className="filters">
        <input className="grow" placeholder="Search: milk, atta, maggi…" value={text} onChange={(e) => setText(e.target.value)} />
        <select value={f.platform} onChange={set("platform")}>
          <option value="">All platforms</option>
          {platforms.map((p) => <option key={p.code} value={p.code}>{p.name}</option>)}
        </select>
        <input type="number" min="0" placeholder="Min ₹" value={f.min_price} onChange={set("min_price")} />
        <input type="number" min="0" placeholder="Max ₹" value={f.max_price} onChange={set("max_price")} />
        <select value={f.sort} onChange={set("sort")}>
          <option value="name">Sort: name</option>
          <option value="price_asc">Price: low to high</option>
          <option value="price_desc">Price: high to low</option>
        </select>
        <label><input type="checkbox" checked={f.in_stock} onChange={set("in_stock")} /> In stock only</label>
      </div>
      <Status error={error} data={data} empty="No products match your search." />
      <div className="grid wide">
        {data?.map((p) => (
          <article className="card" key={p.id}>
            <div className="row">
              <img src={p.image_url} alt={p.name} />
              <div>
                <h3>{p.name}</h3>
                <span className="muted">{p.category}</span>
                <div className="price">
                  {p.lowest_price_paise ? `Lowest ${rupees(p.lowest_price_paise)}` : "Out of stock"}
                </div>
              </div>
            </div>
            {p.offers.map((o) => (
              <div className={`offer ${o.is_lowest ? "best" : ""}`} key={o.platform_code}>
                <div>
                  <strong>{o.platform}</strong> {o.is_lowest && <span className="badge">Lowest</span>}
                  <div className="muted small">
                    {o.available ? `In stock · ${o.delivery_minutes} min` : "Out of stock"}
                    <br />Updated {new Date(o.last_updated).toLocaleString("en-IN")}
                  </div>
                </div>
                <div className="right">
                  <strong>{rupees(o.price_paise)}</strong>
                  {o.discount_percent > 0 && (
                    <div className="small"><s className="muted">{rupees(o.mrp_paise)}</s> {o.discount_percent}% off</div>
                  )}
                </div>
              </div>
            ))}
          </article>
        ))}
      </div>
    </>
  );
}
