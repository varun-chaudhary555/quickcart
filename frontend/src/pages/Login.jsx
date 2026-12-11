import { useState } from "react";
import { api } from "../api";

export default function Login({ onLogin }) {
  const [register, setRegister] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "customer", shop_name: "" });
  const [error, setError] = useState("");
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      const body = register ? form : { email: form.email, password: form.password };
      onLogin(await api(`/api/auth/${register ? "register" : "login"}`, { method: "POST", body }));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h1>{register ? "Create account" : "Log in"}</h1>
      {register && (
        <>
          <label>Name<input required minLength={2} value={form.name} onChange={set("name")} /></label>
          <label>I am a
            <select value={form.role} onChange={set("role")}>
              <option value="customer">Customer</option>
              <option value="vendor">Vendor</option>
            </select>
          </label>
          {form.role === "vendor" && <label>Shop name<input required value={form.shop_name} onChange={set("shop_name")} /></label>}
        </>
      )}
      <label>Email<input type="email" required value={form.email} onChange={set("email")} /></label>
      <label>Password<input type="password" required minLength={register ? 8 : 1} value={form.password} onChange={set("password")} /></label>
      {error && <p className="error">{error}</p>}
      <button>{register ? "Register" : "Log in"}</button>
      <button type="button" className="ghost" onClick={() => setRegister(!register)}>
        {register ? "I already have an account" : "New here? Register"}
      </button>
    </form>
  );
}
