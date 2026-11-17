import { useEffect, useState } from "react";

function Products() {
  const [products, setProducts] = useState([]);
  const [editId, setEditId] = useState(null);
  const [name, setName] = useState("");
  const [price, setPrice] = useState("");
  const [newName, setNewName] = useState("");
  const [newPrice, setNewPrice] = useState("");
  const [msg, setMsg] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const res = await fetch("/api/products");
        if (!res.ok) throw new Error();
        setProducts(await res.json());
        setMsg("");
      } catch {
        setMsg("Run backend: npm run server");
      }
    }
    load();
  }, []);

  function startEdit(p) {
    setEditId(p.id);
    setName(p.name);
    setPrice(String(p.price));
  }

  async function save() {
    const res = await fetch(`/api/products/${editId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, price: Number(price) }),
    });
    if (!res.ok) {
      setMsg("Update failed.");
      return;
    }
    const updated = await res.json();
    setProducts((list) => list.map((p) => (p.id === editId ? updated : p)));
    setEditId(null);
    setMsg("Saved.");
  }

  async function addProduct(e) {
    e.preventDefault();
    const res = await fetch("/api/products", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: newName, price: Number(newPrice) }),
    });
    if (!res.ok) {
      setMsg("Add failed — enter name and price.");
      return;
    }
    const created = await res.json();
    setProducts((list) => [...list, created]);
    setNewName("");
    setNewPrice("");
    setMsg("Product added.");
  }

  return (
    <div>
      <h2>Product Records (REST API)</h2>
      {msg && <p className="status">{msg}</p>}
      <form onSubmit={addProduct}>
        <input
          placeholder="Name"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
        />{" "}
        <input
          type="number"
          placeholder="Price"
          value={newPrice}
          onChange={(e) => setNewPrice(e.target.value)}
        />{" "}
        <button type="submit">Add Product</button>
      </form>
      <br />
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>Name</th>
            <th>Price (₹)</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>
          {products.map((p) => (
            <tr key={p.id}>
              <td>{p.id}</td>
              {editId === p.id ? (
                <>
                  <td>
                    <input value={name} onChange={(e) => setName(e.target.value)} />
                  </td>
                  <td>
                    <input
                      type="number"
                      value={price}
                      onChange={(e) => setPrice(e.target.value)}
                    />
                  </td>
                  <td>
                    <button type="button" onClick={save}>
                      Save
                    </button>
                    <button type="button" onClick={() => setEditId(null)}>
                      Cancel
                    </button>
                  </td>
                </>
              ) : (
                <>
                  <td>{p.name}</td>
                  <td>{p.price}</td>
                  <td>
                    <button type="button" onClick={() => startEdit(p)}>
                      Edit
                    </button>
                  </td>
                </>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default Products;