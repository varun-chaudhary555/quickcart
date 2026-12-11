import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import Admin from "./pages/Admin";
import Cart from "./pages/Cart";
import Compare from "./pages/Compare";
import Login from "./pages/Login";
import Orders from "./pages/Orders";
import Shop from "./pages/Shop";
import Vendor from "./pages/Vendor";
import "./styles.css";

const stored = (key, fallback) => {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
};
const HOME = { customer: "shop", vendor: "vendor", admin: "admin" };

function App() {
  const [page, setPage] = useState(location.hash.slice(1) || "compare");
  const [user, setUser] = useState(() => stored("user", null));
  const [cart, setCart] = useState(() => stored("cart", []));

  useEffect(() => {
    const onHash = () => setPage(location.hash.slice(1) || "compare");
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);
  useEffect(() => localStorage.setItem("cart", JSON.stringify(cart)), [cart]);

  function onLogin({ token, user }) {
    localStorage.setItem("token", token);
    localStorage.setItem("user", JSON.stringify(user));
    setUser(user);
    location.hash = HOME[user.role];
  }
  function logout() {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    setUser(null);
    location.hash = "login";
  }
  const addToCart = (p) =>
    setCart((old) => old.some((i) => i.id === p.id)
      ? old.map((i) => (i.id === p.id ? { ...i, quantity: i.quantity + 1 } : i))
      : [...old, { id: p.id, name: p.name, vendor: p.vendor, price_paise: p.price_paise, quantity: 1 }]);

  const count = cart.reduce((n, i) => n + i.quantity, 0);
  // The UI only hides pages; the real permission check is in the backend.
  const guard = (role, element) => (user?.role === role ? element : <Login onLogin={onLogin} />);
  const pages = {
    compare: <Compare />,
    shop: <Shop cart={cart} addToCart={addToCart} />,
    cart: <Cart cart={cart} setCart={setCart} user={user} />,
    orders: guard("customer", <Orders />),
    vendor: guard("vendor", <Vendor user={user} />),
    admin: guard("admin", <Admin />),
    login: <Login onLogin={onLogin} />,
  };
  const link = (id, label) => <a href={`#${id}`} className={page === id ? "active" : ""}>{label}</a>;

  return (
    <>
      <header>
        <strong>QuickCart</strong>
        <nav>
          {link("compare", "Compare prices")}
          {link("shop", "Shop")}
          {link("cart", `Cart (${count})`)}
          {user?.role === "customer" && link("orders", "My orders")}
          {user?.role === "vendor" && link("vendor", "Vendor panel")}
          {user?.role === "admin" && link("admin", "Admin panel")}
          {user ? <button className="ghost" onClick={logout}>Log out {user.name}</button> : link("login", "Log in")}
        </nav>
      </header>
      <main>{pages[page] || pages.compare}</main>
    </>
  );
}

createRoot(document.getElementById("root")).render(<App />);
