import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';

export const orderStatusLabels: Record<string, string> = {
  pending_payment: 'در انتظار پرداخت', processing: 'در حال پردازش',
  shipped: 'ارسال شده', delivered: 'تحویل شده', expired: 'منقضی شده', cancelled: 'لغو شده',
};
export const paymentStatusLabels: Record<string, string> = {
  created: 'ایجاد شده', initiation_pending: 'در انتظار شروع پرداخت',
  awaiting_customer: 'در انتظار پرداخت مشتری', verification_pending: 'در انتظار تأیید',
  succeeded: 'موفق', failed: 'ناموفق', expired: 'منقضی شده',
  reconciliation_required: 'در حال بررسی نتیجه پرداخت',
};

export function ErrorText({ error }: { error: string }) {
  return error ? <p role="alert" className="text-red-700 text-sm mt-3">{error}</p> : null;
}

export function useRequest<T>(key: string, request: () => Promise<{ data: T }>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    setData(null);
    request().then(response => { if (active) setData(response.data); })
      .catch(() => { if (active) setError('دریافت اطلاعات ناموفق بود.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
    // The stable key represents every input used by the request callback.
  }, [key]);
  return { data, error, loading };
}

export function useLoad<T>(url: string) {
  return useRequest<T>(url, () => api.get(url));
}


export function ProductImageView({ src, alt, className = '' }: { src?: string; alt: string; className?: string }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [src]);
  if (!src || failed) return <span role="img" aria-label={alt} className="text-5xl">☕</span>;
  return <img className={className} src={src} alt={alt} onError={() => setFailed(true)} />;
}

export function ProductGrid({ products }: { products: any[] }) {
  return <div className="grid-products">{products.map(product => <Link key={product.id} to={`/products/${product.slug}`} className="card hover:shadow-md transition">
    <div className="aspect-[4/3] rounded-xl bg-[#f1ebe5] flex items-center justify-center overflow-hidden">
      <ProductImageView
        className="w-full h-full object-cover"
        src={product.images?.find((image: any) => image.primary)?.url || product.images?.[0]?.url}
        alt={product.images?.find((image: any) => image.primary)?.alt || product.images?.[0]?.alt || product.name}
      />
    </div>
    <h3 className="font-bold mt-4">{product.name}</h3>
    <p className="muted text-sm mt-2 line-clamp-2">{product.description}</p>
    <p className="text-sm mt-3">{product.variants?.some((variant: any) => variant.is_purchasable)
      ? `${Math.min(...product.variants.filter((variant: any) => variant.is_purchasable).map((variant: any) => variant.price_toman)).toLocaleString('fa-IR')} تومان`
      : 'ناموجود'}</p>
  </Link>)}</div>;
}

export function AuthCard({ title, children, onSubmit }: { title: string; children: any; onSubmit: (event: any) => void }) {
  return <div className="max-w-md mx-auto card"><h1 className="text-2xl font-bold mb-6">{title}</h1>
    <form className="space-y-4" onSubmit={onSubmit}>{children}</form></div>;
}
