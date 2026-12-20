import { StaffLogin, ManagementLayout, Overview, ManagementSection } from '../pages/manage/Management';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Layout } from '../components/Layout';
import { ProtectedRoute } from '../components/ProtectedRoute';
import { HomePage } from '../pages/home/HomePage';
import { ProductsPage, CategoryPage } from '../pages/products/ProductsPage';
import { ProductDetailPage } from '../pages/product-detail/ProductDetailPage';
import { LoginPage, RegisterPage, VerifyPhonePage, ForgotPasswordPage } from '../pages/auth/AuthPages';
import { CartPage } from '../pages/cart/CartPage';
import { CheckoutPage } from '../pages/checkout/CheckoutPage';
import { AccountPage, ProfilePage, AddressesPage } from '../pages/account/AccountPages';
import { OrdersPage, OrderDetailPage } from '../pages/orders/OrderPages';
import { PaymentResultPage, ContactPage, DevelopmentPaymentPage } from '../pages/payments/PaymentPages';

export function AppRoutes() {
  return <BrowserRouter><Routes>
    <Route path="manage/login" element={<StaffLogin/>}/>
    <Route path="manage" element={<ManagementLayout/>}><Route index element={<Overview/>}/><Route path=":section" element={<ManagementSection/>}/></Route>
    <Route element={<Layout />}>
      <Route index element={<HomePage />} />
      <Route path="products" element={<ProductsPage />} />
      <Route path="categories/:slug" element={<CategoryPage />} />
      <Route path="products/:slug" element={<ProductDetailPage />} />
      <Route path="login" element={<LoginPage />} />
      <Route path="register" element={<RegisterPage />} />
      <Route path="verify-phone" element={<VerifyPhonePage />} />
      <Route path="forgot-password" element={<ForgotPasswordPage />} />
      <Route path="payment-result" element={<PaymentResultPage />} />
      {import.meta.env.DEV && <Route path="dev-payment/:attemptId" element={<ProtectedRoute />}>
        <Route index element={<DevelopmentPaymentPage />} />
      </Route>}
      <Route path="contact" element={<ContactPage />} />
      <Route element={<ProtectedRoute />}>
        <Route path="cart" element={<CartPage />} />
        <Route path="checkout" element={<CheckoutPage />} />
        <Route path="account" element={<AccountPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="addresses" element={<AddressesPage />} />
        <Route path="orders" element={<OrdersPage />} />
        <Route path="orders/:number" element={<OrderDetailPage />} />
      </Route>
    </Route>
  </Routes></BrowserRouter>;
}
