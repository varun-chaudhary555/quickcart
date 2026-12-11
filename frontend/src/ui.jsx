import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

// Load data from the API and allow reloading after a change.
export function useApi(path) {
  const [state, setState] = useState({ data: null, error: "" });
  const reload = useCallback(
    () =>
      api(path).then(
        (data) => setState({ data, error: "" }),
        (e) => setState({ data: null, error: e.message })
      ),
    [path]
  );
  useEffect(() => { reload(); }, [reload]);
  return { ...state, reload };
}

export function Status({ error, data, empty }) {
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p className="muted">Loading…</p>;
  if (data.length === 0) return <p className="muted">{empty}</p>;
  return null;
}

export const Table = ({ head, children }) => (
  <div className="scroll">
    <table>
      <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>
);
