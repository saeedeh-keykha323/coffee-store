import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { paymentsApi } from '../../services/api/payments';
import { ordersApi } from '../../services/api/orders';
import { shippingApi } from '../../services/api/shipping';
import { ErrorText, orderStatusLabels, useRequest } from '../shared';
export function PaymentResultPage(){
 const [orderNumber]=useState(()=>sessionStorage.getItem('pendingOrderNumber')||'');
 const {data,error,loading}=useRequest(orderNumber?`payment-result:${orderNumber}`:'payment-result-empty',()=>orderNumber?ordersApi.detail(orderNumber):ordersApi.list(1));
 useEffect(()=>{if(orderNumber&&data?.status&&data.status!=='pending_payment'){sessionStorage.removeItem('checkoutIdempotencyKey');sessionStorage.removeItem('paymentIdempotencyKey');sessionStorage.removeItem('checkoutCartFingerprint');sessionStorage.removeItem('pendingOrderNumber')}},[orderNumber,data?.status]);
 return <div className="card max-w-lg mx-auto text-center"><h1 className="text-2xl font-bold">نتیجه پرداخت</h1><p className="mt-4">وضعیت پرداخت فقط بر اساس وضعیت ثبت‌شده در سرور نمایش داده می‌شود؛ پارامترهای بازگشتی درگاه مرجع تأیید نیستند.</p>{loading&&<p role="status">در حال بررسی سفارش...</p>}{error&&<ErrorText error={error} />}{data?.status&&<p className="mt-3">وضعیت سفارش: {orderStatusLabels[data.status]||data.status}</p>}{orderNumber&&data?.status==='pending_payment'&&<p className="muted mt-3">نتیجه هنوز قطعی نیست؛ سفارش در حال بررسی است و موجودی تا تعیین تکلیف حفظ می‌شود.</p>}{!orderNumber&&<p className="muted mt-3">برای مشاهده نتیجه معتبر، سفارش را از فهرست سفارش‌های حساب خود باز کنید.</p>}<Link to="/orders" className="btn inline-block mt-5">مشاهده سفارش‌ها</Link></div>
}
export function ContactPage(){const {data,error,loading}=useRequest<any>('store-contact',()=>shippingApi.contact());return <div className="card max-w-2xl"><h1 className="text-2xl font-bold">تماس با فروشگاه</h1>{loading&&<p role="status">در حال دریافت اطلاعات...</p>}{error&&<ErrorText error={error}/>}{data?.phone&&<p className="mt-4">تلفن: {data.phone}</p>}{data?.email&&<p className="mt-2">ایمیل: <a className="underline" href={`mailto:${data.email}`}>{data.email}</a></p>}{data?.address&&<p className="mt-2">نشانی: {data.address}</p>}{data?.support_hours&&<p className="mt-2">ساعات پاسخ‌گویی: {data.support_hours}</p>}{!data?.phone&&!data?.email&&!data?.address&&!data?.support_hours&&<p className="mt-4">اطلاعات تماس فروشگاه هنوز توسط مدیر تنظیم نشده است.</p>}</div>}


export function DevelopmentPaymentPage(){
 const {attemptId=''}=useParams(); const [message,setMessage]=useState('');
 const complete=async(outcome:'success'|'failure'|'unknown')=>{try{const r=await paymentsApi.completeDevelopment(Number(attemptId), outcome);setMessage(`وضعیت پرداخت: ${r.data.status}`);sessionStorage.removeItem('checkoutIdempotencyKey');sessionStorage.removeItem('paymentIdempotencyKey');sessionStorage.removeItem('checkoutCartFingerprint')}catch(e:any){setMessage(e.response?.data?.error?.message||'پرداخت آزمایشی انجام نشد.')}};
 return <div className="card max-w-lg mx-auto"><h1 className="text-2xl font-bold">درگاه پرداخت توسعه</h1><p className="mt-3">این صفحه فقط در محیط توسعه فعال است و جایگزین درگاه واقعی نیست.</p><div className="flex flex-wrap gap-3 mt-6"><button className="btn" onClick={()=>void complete('success')}>شبیه‌سازی پرداخت موفق</button><button className="btn" onClick={()=>void complete('failure')}>شبیه‌سازی پرداخت ناموفق</button><button className="btn" onClick={()=>void complete('unknown')}>شبیه‌سازی نتیجه نامشخص</button></div><p className="mt-4" role="status">{message}</p><Link className="underline mt-4 inline-block" to="/orders">مشاهده سفارش‌ها</Link></div>
}
