import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { paymentsApi } from '../../services/api/payments';
import { ordersApi } from '../../services/api/orders';
import { formatToman } from '../../utils/currency';
import { ErrorText, orderStatusLabels, paymentStatusLabels, useRequest } from '../shared';
export function OrdersPage(){const [page,setPage]=useState(1);const {data,error,loading}=useRequest<any>(`orders:${page}`,()=>ordersApi.list(page));return <><h1 className="text-2xl font-bold mb-5">سفارش‌های من</h1>{loading&&<p role="status">در حال بارگذاری سفارش‌ها...</p>}{error&&<ErrorText error={error}/>} {(data?.results||[]).length===0&&!loading&&!error&&<p className="card">هنوز سفارشی ثبت نکرده‌اید.</p>}{(data?.results||[]).map((o:any)=><Link className="card block mb-3" key={o.order_number} to={`/orders/${o.order_number}`}><b>{o.order_number}</b><p>{orderStatusLabels[o.status]||o.status} — {formatToman(o.total_rial)}</p></Link>)}<div className="flex justify-center gap-4 mt-6"><button className="btn" disabled={!data?.previous} onClick={()=>setPage(p=>Math.max(1,p-1))}>قبلی</button><span className="py-3">صفحه {data?.current_page||page}</span><button className="btn" disabled={!data?.next} onClick={()=>setPage(p=>p+1)}>بعدی</button></div></>}
export function OrderDetailPage(){
 const {number=''}=useParams();
 const {data,error,loading}=useRequest<any>(`order:${number}`,()=>ordersApi.detail(number));
 const [retrying,setRetrying]=useState(false);
 const [retryBlocked,setRetryBlocked]=useState(false);
 const [retryMessage,setRetryMessage]=useState('');
 const payments=data?.payments||[];
 useEffect(()=>{if(data&&data.status!=='pending_payment'&&sessionStorage.getItem('pendingOrderNumber')===data.order_number){sessionStorage.removeItem('checkoutIdempotencyKey');sessionStorage.removeItem('paymentIdempotencyKey');sessionStorage.removeItem('checkoutCartFingerprint');sessionStorage.removeItem('pendingOrderNumber')}},[data?.status,data?.order_number]);
 const terminalNegative=payments.every((payment:any)=>['failed','expired'].includes(payment.status));
 const canRetry=Boolean(data&&data.status==='pending_payment'&&new Date(data.payment_deadline).getTime()>Date.now()&&terminalNegative&&!retryBlocked);
 const retryPayment=async()=>{
  setRetrying(true);setRetryMessage('');
  try{
   const response=await paymentsApi.initiate(number, crypto.randomUUID());
   if(response.data.redirect_url){window.location.assign(response.data.redirect_url);return;}
   if(response.data.status!=='failed')setRetryBlocked(true);
   setRetryMessage(response.data.status==='reconciliation_required'?'نتیجه پرداخت نامشخص است و در حال بررسی خواهد بود.':'وضعیت پرداخت: '+response.data.status);
  }catch(e:any){if(e.response?.data?.error?.code==='payment_rule')setRetryBlocked(true);setRetryMessage(e.response?.data?.error?.message||'شروع پرداخت مجدد ممکن نشد.');}
  finally{setRetrying(false)}
 };
 if(loading)return <p role="status">در حال بارگذاری سفارش...</p>;
 if(error)return <ErrorText error={error}/>;
 if(!data)return <p>سفارش یافت نشد.</p>;
 const a=data.address_snapshot||{};
 return <div className="card">
  <h1 className="text-2xl font-bold">سفارش {data.order_number}</h1>
  <p className="mt-3">وضعیت: {orderStatusLabels[data.status]||data.status}</p>
  {data.items.map((i:any)=><div className="flex justify-between py-2 border-b" key={i.sku}><span>{i.product_name} / {i.variant_title} × {i.quantity}</span><span>{formatToman(i.line_total_rial)}</span></div>)}
  <p className="mt-4 font-bold">مبلغ کالاها: {formatToman(data.subtotal_rial)}</p><p>هزینه ارسال: {formatToman(data.shipping_rial)}</p><p className="font-bold">مبلغ نهایی: {formatToman(data.total_rial)}</p>
  <h2 className="font-bold mt-6">نشانی ثبت‌شده برای سفارش</h2><p>{a.recipient_name} — {a.recipient_mobile}</p><p>{a.province}، {a.city}، {a.full_address}، پلاک {a.building_number} {a.unit}</p>
  <h2 className="font-bold mt-6">پرداخت‌ها</h2>{payments.map((p:any,i:number)=><p key={i}>{paymentStatusLabels[p.status]||p.status} — {formatToman(p.amount_rial)} — {p.reference||'بدون شناسه رهگیری'}</p>)}
  {canRetry&&<div className="mt-5"><button className="btn" disabled={retrying} onClick={()=>void retryPayment()}>{retrying?'در حال اتصال به درگاه...':'تلاش مجدد برای پرداخت'}</button></div>}{retryMessage&&<p className="mt-3" role="status">{retryMessage}</p>}
  {data.status==='pending_payment'&&!canRetry&&<p className="mt-4" role="status">{payments.some((payment:any)=>payment.status==='succeeded')?'پرداخت تأیید شده است، اما سفارش برای بررسی رزرو موجودی متوقف شده؛ از پرداخت مجدد خودداری کنید.':'اگر نتیجه پرداخت نامشخص است، موجودی تا پایان بررسی آزاد نمی‌شود. از تلاش مجدد تا تعیین تکلیف پرداخت خودداری کنید.'}</p>}
  <h2 className="font-bold mt-6">ارسال</h2><p>حامل: {data.shipment?.carrier||'ثبت نشده'}</p><p>کد رهگیری: {data.shipment?.tracking_code||'ثبت نشده'}</p>
 </div>
}
