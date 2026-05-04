
import React, { useEffect, useMemo, useState } from 'react';
import products from './productData.json';

function getProductIdFromPath() {
  const match = window.location.pathname.match(/\/product\/(\d+)/);
  return match ? Number(match[1]) : 1;
}

function formatPlatformName(name) {
  if (!name) return '—';

  const normalized = String(name).toLowerCase();

  if (normalized.includes('blinkit')) return 'Blinkit';
  if (normalized.includes('zepto')) return 'Zepto';
  if (normalized.includes('instamart') || normalized.includes('swiggy')) {
    return 'Instamart';
  }

  return name;
}

function formatTimestamp(value) {
  if (!value) return '—';

  const stringValue = String(value);

  if (/^\d+$/.test(stringValue)) {
    return new Date(Number(stringValue) * 1000).toISOString();
  }

  return stringValue;
}

function StateBlock({ type, title, message }) {
  return (
    <div className={`state state-${type}`}>
      <strong>{title}</strong>
      <p>{message}</p>
    </div>
  );
}

function ProductHeader({ product }) {
  return (
    <section className="card header-card">
      <div>
        <p className="eyebrow">{product.brand}</p>
        <h1>{product.name}</h1>
        <p className="muted">Internal product ID: {product.id}</p>
        <p className="muted small">Canonical key: {product.canonical_key}</p>
      </div>

      {product.image_url ? (
        <img src={product.image_url} alt={product.name} />
      ) : (
        <div className="image-placeholder">No image</div>
      )}
    </section>
  );
}

function PriceComparisonTable({ platforms }) {
  if (!platforms || platforms.length === 0) {
    return (
      <StateBlock
        type="empty"
        title="No platform prices"
        message="This product has no mapped platform listings yet."
      />
    );
  }

  return (
    <section className="card">
      <h2>Price comparison</h2>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Platform</th>
              <th>Current price</th>
              <th>MRP</th>
              <th>Discount</th>
              <th>Last scraped</th>
            </tr>
          </thead>

          <tbody>
            {platforms.map((p) => (
              <tr key={p.platform}>
                <td>{formatPlatformName(p.platform)}</td>
                <td>{p.selling_price != null ? `₹${p.selling_price}` : '—'}</td>
                <td>{p.mrp != null ? `₹${p.mrp}` : '—'}</td>
                <td>{p.discount_percent != null ? `${p.discount_percent}%` : '—'}</td>
                <td>{formatTimestamp(p.last_scraped_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function AvailabilitySummary({ platforms }) {
  if (!platforms || platforms.length === 0) {
    return (
      <StateBlock
        type="empty"
        title="No availability data"
        message="No pincode-level availability rows were found."
      />
    );
  }

  return (
    <section className="card">
      <h2>Availability</h2>

      <div className="availability-grid">
        {platforms.map((p) => (
          <div className="availability-card" key={p.platform}>
            <h3>{formatPlatformName(p.platform)}</h3>
            <p className="big">
              Live in {p.live_pincodes} of {p.total_pincodes} pincodes
            </p>

            {p.out_of_stock_pincodes.length > 0 ? (
              <p className="muted">
                Out of stock: {p.out_of_stock_pincodes.join(', ')}
              </p>
            ) : (
              <p className="muted">
                No out-of-stock pincodes in this snapshot.
              </p>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

function ProductDetailPage({ productId }) {
  const [status, setStatus] = useState('loading');

  const product = useMemo(
    () => products.find((item) => item.id === productId),
    [productId]
  );

  useEffect(() => {
    const timer = setTimeout(() => {
      setStatus(product ? 'ready' : 'empty');
    }, 300);

    return () => clearTimeout(timer);
  }, [product]);

  if (status === 'loading') {
    return (
      <StateBlock
        type="loading"
        title="Loading product"
        message="Preparing product detail view..."
      />
    );
  }

  if (status === 'error') {
    return (
      <StateBlock
        type="error"
        title="Something went wrong"
        message="The product data could not be loaded."
      />
    );
  }

  if (!product) {
    return (
      <StateBlock
        type="empty"
        title="Product not found"
        message={`No product exists for ID ${productId}. Try /product/1.`}
      />
    );
  }

  return (
    <main>
      <ProductHeader product={product} />
      <PriceComparisonTable platforms={product.platforms} />
      <AvailabilitySummary platforms={product.platforms} />
    </main>
  );
}

export default function App() {
  const productId = getProductIdFromPath();

  return (
    <div className="page">
      <div className="topbar">RevQ Product Detail Slice</div>
      <ProductDetailPage productId={productId} />
    </div>
  );
}
