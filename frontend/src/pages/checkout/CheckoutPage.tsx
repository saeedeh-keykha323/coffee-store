import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { checkoutApi } from '../../services/api/checkout';
import { paymentsApi } from '../../services/api/payments';
import { accountApi } from '../../services/api/account';
import { formatToman } from '../../utils/currency';
import { ErrorText, useRequest } from '../shared';
export function CheckoutPage(){
 const navigate=useNavigate();
 const {data:summary,error:summaryError,loading:summaryLoading}=useRequest<any>('checkout-summary',()=>checkoutApi.summary());
 const {data:addresses,error:addressError}=useRequest<any>('checkout-addresses',()=>accountApi.addresses());
 const [address,setAddress]=useState('');
 const [confirmPriceChanges,setConfirmPriceChanges]=useState(false);
 const [message,setMessage]=useState('');
 const [submitting,setSubmitting]=useState(false);
 const [checkoutKey,setCheckoutKey]=useState(()=>sessionStorage.getItem('checkoutIdempotencyKey')||crypto.randomUUID());
 const [cartFingerprint,setCartFingerprint]=useState(()=>sessionStorage.getItem('checkoutCartFingerprint')||'');
 const [paymentKey,setPaymentKey]=useState(()=>sessionStorage.getItem('paymentIdempotencyKey')||crypto.randomUUID());
 useEffect(()=>{if(!summaryLoading&&!summaryError&&summary&&summary.items?.length===0)navigate('/cart',{replace:true})},[summaryLoading,summaryError,summary,navigate]);
 const priceChanges=summary?.price_changes||[];
 const addressRows=addresses?.results||addresses||[];
 useEffect(()=>{sessionStorage.setItem('checkoutIdempotencyKey',checkoutKey)},[checkoutKey]);
 useEffect(()=>{sessionStorage.setItem('paymentIdempotencyKey',paymentKey)},[paymentKey]);
 useEffect(()=>{if(summary?.cart_fingerprint&&summary.items?.length){const stored=sessionStorage.getItem('checkoutCartFingerprint');if(stored&&stored!==summary.cart_fingerprint){setCheckoutKey(crypto.randomUUID());setPaymentKey(crypto.randomUUID())}setCartFingerprint(summary.cart_fingerprint);sessionStorage.setItem('checkoutCartFingerprint',summary.cart_fingerprint)}},[summary?.cart_fingerprint,summary?.items?.length]);
 const submitOrder=async()=>{
  if(submitting)return;
  setSubmitting(true);
  setMessage('');
  try{
   const orderResponse=await checkoutApi.create({
    address_id:address,
    cart_fingerprint:cartFingerprint||summary?.cart_fingerprint||'',
    confirm_price_changes:confirmPriceChanges,
    confirmed_prices:Object.fromEntries(priceChanges.map((change:any)=>[String(change.variant_id),change.current_price_rial]))
   }, checkoutKey);
   sessionStorage.setItem('pendingOrderNumber',orderResponse.data.order_number);
   const paymentResponse=await paymentsApi.initiate(orderResponse.data.order_number, paymentKey);
   if(paymentResponse.data.redirect_url){window.location.assign(paymentResponse.data.redirect_url);return;}
   if(paymentResponse.data.status==='failed'){
    setPaymentKey(crypto.randomUUID());
    setMessage('شروع پرداخت انجام نشد. می‌توانید دوباره تلاش کنید.');
   }else if(paymentResponse.data.status==='succeeded'){
    sessionStorage.removeItem('checkoutIdempotencyKey');sessionStorage.removeItem('paymentIdempotencyKey');sessionStorage.removeItem('checkoutCartFingerprint');sessionStorage.removeItem('pendingOrderNumber');
    setMessage('پرداخت با موفقیت تأیید شده است.');
   }else{
    setMessage('نتیجه شروع پرداخت قطعی نیست؛ موجودی محفوظ مانده و وضعیت در حال بررسی است.');
   }
  }catch(e:any){
   if(e.response?.data?.error?.code==='payment_unavailable')setPaymentKey(crypto.randomUUID());
   setMessage(e.response?.data?.error?.message||'ثبت سفارش یا شروع پرداخت ممکن نشد.');
  }finally{setSubmitting(false)}
 };
 return <div className="max-w-2xl mx-auto">
  <h1 className="text-2xl font-bold mb-5">تکمیل سفارش</h1>
  <div className="card">
   {summaryLoading&&<p role="status">در حال دریافت خلاصه سفارش...</p>}{summaryError&&<ErrorText error={summaryError}/>}{addressError&&<ErrorText error={addressError}/>}
   <h2 className="font-bold">خلاصه سفارش</h2>
   {!summaryLoading&&summary?.items?.length===0&&<p className="mt-3">سبد خرید خالی است.</p>}
   {summary?.items?.map((item:any)=><div key={item.sku} className="flex justify-between gap-4 py-2 border-b"><span>{item.product} — {item.variant} × {item.quantity}</span><span>{formatToman(item.line_total_rial)}</span></div>)}
   <div className="flex justify-between mt-4"><span>جمع کالاها</span><b>{formatToman(summary?.subtotal_rial||0)}</b></div>
   <div className="flex justify-between mt-2"><span>هزینه ارسال</span><b>{summary?.shipping_configured?formatToman(summary.shipping_rial):'هنوز تنظیم نشده'}</b></div>
   <div className="flex justify-between mt-3 text-lg"><span>مبلغ نهایی</span><b>{summary?.total_rial!=null?formatToman(summary.total_rial):'—'}</b></div>
   {!summary?.shipping_configured&&<p className="text-red-700 mt-3" role="alert">ثبت سفارش تا زمان تنظیم هزینه ارسال توسط فروشگاه غیرفعال است.</p>}
   {priceChanges.length>0&&<div className="mt-5 rounded-xl border border-amber-400 p-4"><p className="font-bold text-amber-900">قیمت برخی محصولات از زمان افزودن به سبد خرید تغییر کرده است.</p>{priceChanges.map((change:any)=><p key={change.sku} className="text-sm mt-2">{change.product} — قیمت قبلی: {formatToman(change.old_price_rial)}؛ قیمت فعلی: {formatToman(change.current_price_rial)}</p>)}<label className="flex gap-2 items-center mt-4"><input type="checkbox" checked={confirmPriceChanges} onChange={e=>setConfirmPriceChanges(e.target.checked)}/> قیمت‌های به‌روز را تأیید می‌کنم.</label></div>}
   {addressRows.length===0&&!addressError&&<p className="mt-5" role="status">هنوز آدرسی ثبت نکرده‌اید. <Link className="underline" to="/addresses">ابتدا یک آدرس ثبت کنید.</Link></p>}
   <label className="block mt-5 mb-2" htmlFor="checkout-address">آدرس ارسال</label>
   <select id="checkout-address" className="field" value={address} onChange={e=>setAddress(e.target.value)}><option value="">انتخاب آدرس</option>{addressRows.map((a:any)=><option key={a.public_id} value={a.public_id}>{a.recipient_name} — {a.city}، {a.full_address}</option>)}</select>
   <button className="btn mt-5" onClick={()=>void submitOrder()} disabled={submitting||!address||!summary?.shipping_configured||!summary?.items?.length||!cartFingerprint||(priceChanges.length>0&&!confirmPriceChanges)}>{submitting?'در حال ثبت...':'ثبت سفارش و پرداخت'}</button>
   <p className="mt-4" role="status">{message}</p>
  </div>
 </div>
}
