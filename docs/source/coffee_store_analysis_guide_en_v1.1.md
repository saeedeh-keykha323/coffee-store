# Coffee Online Store – Business Analysis Guide

**Version:** 1.1  
**Date:** 2026-12-13  
**Status:** Finalized MVP business baseline; external provider selection and launch credentials remain deployment dependencies.

## 1. Document Purpose and Project Approach

This document defines the business needs, roles, pages, features, rules, constraints, scenarios, and scope of the initial version of the coffee online store. Its purpose is to answer the question, “What system should be built?” rather than select technologies or explain implementation methods.

Guiding principle: **Professional and extensible analysis with a controlled implementation scope.**

The selection of programming languages, frameworks, architecture, database, API, token-storage method, and deployment approach is deferred to the technical design stage.

Decision status:
- **Finalized decisions:** Business and implementation policies explicitly settled for the MVP.
- **External dependencies:** Third-party providers and credentials intentionally not selected yet.
- **Launch checks:** Legal, operational, and deployment checks that must be completed before the real store goes live.

This version incorporates the finalized decisions in Sections 19 and 20. Those decisions supersede conflicting Pending/Open wording elsewhere in this document.

## 2. Business Overview

The system is a **single-vendor B2C online store** selling two product groups:

1. Coffee, with attributes such as country of origin, roast level, weight, and grind type.
2. Coffee accessories, with attributes such as material, capacity, dimensions, and compatibility.

Objectives:
- Display and search products.
- Customer registration and login.
- Manage variants, prices, and inventory.
- Place orders and make online payments.
- Track order and shipping status.
- Provide a store administration panel.

Success criteria:
- A customer can complete the purchasing process without administrator assistance.
- Orders and payment results can be tracked.
- Negative inventory and overselling do not occur.
- Customers cannot access other customers' information.
- The administrator can perform the store's day-to-day operations.

## 3. Confirmed Business Decisions

| ID | Decision |
|---|---|
| BD-01 | Sale of coffee and related accessories |
| BD-02 | B2C sales model; wholesale sales are outside the current scope |
| BD-03 | Single-vendor store |
| BD-04 | Support for product variants |
| BD-05 | Purchasing requires an account |
| BD-06 | Inventory is managed by the store administrator |
| BD-07 | Two primary roles: Customer and Administrator |
| BD-08 | Product browsing is available without login |
| BD-09 | Orders may only be placed by an active customer account with a verified phone number |
| BD-10 | Registration uses a mobile number and password |
| BD-11 | Mobile-number verification through OTP during registration |
| BD-12 | Password recovery through SMS OTP |
| BD-13 | Customer cart is retained after logout |
| BD-14 | Cart prices are based on the store's current prices; any price change before order creation is communicated to the customer |

Normal login uses a mobile number and password. OTP is used for registration and password recovery, not normal login. Each account must have a unique mobile number. An account must not be allowed to place an order before its phone number is verified.

## 4. Users and Roles

### 4.1 Guest

- Browse the home page, product list, categories, and product details.
- Search and filter products.
- Log in or start registration.
- Cannot place an order.

### 4.2 Customer

- Register and verify a mobile number.
- Log in and log out.
- View and edit permitted profile information.
- Recover a password using OTP.
- Manage addresses.
- Select variants, manage the cart, and place orders.
- Make online payments.
- View orders and shipping status.
- Access only information belonging to themselves.

### 4.3 Administrator

- Manage products, images, categories, and variants.
- View and adjust inventory.
- View and manage orders.
- View payment records.
- Record shipping information and tracking codes.
- View essential customer information.

Only one administrative role is considered in the MVP. There are no separate warehouse-staff, support, accountant, or multiple-level administrator roles.

## 5. System Page Map

### 5.1 Public Pages

| ID | Page | Components and Function |
|---|---|---|
| PG-01 | Home Page | Store introduction, categories, featured/new products, and purchasing journey |
| PG-02 | Product Listing | Listing, search, filtering, and sorting |
| PG-03 | Category | Products in a group such as coffee or accessories |
| PG-04 | Product Details | Images, descriptions, attributes, variants, price, and stock |
| PG-05 | Login | Mobile number and password |
| PG-06 | Registration | Mobile number and password |
| PG-07 | Phone Verification | OTP entry to complete registration |
| PG-08 | Forgot Password | Enter mobile number to start recovery |
| PG-09 | Recovery Code Verification | Enter and validate OTP |
| PG-10 | New Password | Set a password after code verification |
| PG-11 | Shopping Cart | Items, variants, quantities, current prices, and total |
| PG-12 | Checkout | Select address, review items, shipping cost, and final amount |
| PG-13 | Payment Result | Successful/failed result and next step |
| PG-14 | Contact Store | Contact methods and support |

### 5.2 Customer Account Pages

| ID | Page | Components and Function |
|---|---|---|
| CU-01 | Account Dashboard | Account summary and section shortcuts |
| CU-02 | Profile | View and edit permitted information |
| CU-03 | My Addresses | Add, edit, delete, and set a default address |
| CU-04 | My Orders | Order list and statuses |
| CU-05 | Order Details | Items, purchase-time prices, address, payment, and shipping |
| CU-06 | Account Information | Account operations and logout |

### 5.3 Administrative Capabilities (Django Admin)

The MVP uses Django Admin as its only administration interface. A separate React administration dashboard and custom React admin pages are not included.

| Capability | Administrative Function |
|---|---|
| Products | Create, edit, deactivate, and search products |
| Categories | Create, edit, and deactivate categories |
| Product Variants | Manage attributes, SKU, price, and variant status |
| Inventory | View stock, perform authorized adjustments, and record reasons |
| Orders | Search, inspect, and manage orders according to permitted state transitions |
| Payments | View payment attempts, verification results, and reconciliation exceptions |
| Shipping | Configure the fixed shipping fee and record shipment/tracking information |
| Customers | View essential customer information subject to permissions |
| Audit and Operations | Review relevant administrative actions and operational exceptions |

All administrative operations must enforce server-side permissions. Hiding controls in the interface is not sufficient.

## 6. Main Scenarios

### 6.1 Purchasing

1. The user finds a product through the listing or search.
2. The user reviews product details and attributes.
3. The user selects the desired available variant.
4. A logged-in customer adds the product to the cart.
5. Price and inventory are checked again.
6. The customer selects an address.
7. Shipping cost and the final amount are displayed.
8. The order is created and enters the payment-pending state.
9. The customer makes an online payment.
10. The payment result is verified and the order status is updated.

### 6.2 Registration

1. The user enters a mobile number and password.
2. The uniqueness of the number is checked.
3. An OTP is sent.
4. The user enters the code.
5. The code is checked for correctness, validity period, and attempt count.
6. Once the code is verified, the account is activated.

### 6.3 Password Recovery

1. The customer enters a mobile number.
2. An OTP is sent.
3. The code is verified.
4. The customer sets a new password.
5. A consumed or expired code cannot be used again.

### 6.4 Order Management

1. The administrator views new orders.
2. After valid payment, the administrator prepares the order.
3. When the order is handed to the carrier, its status is changed to Shipped and the tracking code is recorded.
4. After delivery, the order status becomes Delivered.

## 7. Functional Requirements

### 7.1 Account and Authentication

- FR-01 Register using a mobile number and password.
- FR-02 Enforce mobile-number uniqueness.
- FR-03 Send and validate OTP for registration.
- FR-04 Prevent order placement before phone verification.
- FR-05 Log in using a mobile number and password.
- FR-06 Log out.
- FR-07 View and edit permitted profile information.
- FR-08 Recover password using OTP.
- FR-09 Enforce OTP validity period, attempt limit, and resend restrictions.
- FR-10 Restrict customers to their own information and orders.
- FR-11 Separate Customer and Administrator roles.
- FR-12 Restrict administrative operations to authorized administrators.

### 7.2 Products and Categories

- FR-13 Display active products to all users.
- FR-14 Display product details.
- FR-15 Display products by category.
- FR-16 Allow administrators to create products.
- FR-17 Allow administrators to edit products.
- FR-18 Deactivate products.
- FR-19 Upload multiple images and designate a primary image.
- FR-20 Manage categories.
- FR-21 Display general and specialized attributes appropriate to the product type.
- FR-22 Display out-of-stock products without allowing purchase.

### 7.3 Variants

- FR-23 Support one or more variants for each product.
- FR-24 Maintain an independent price for each variant.
- FR-25 Maintain independent inventory for each variant.
- FR-26 Enforce a unique SKU for each variant.
- FR-27 Allow customers to select a variant.
- FR-28 Display only active and purchasable variants for purchase.
- FR-29 Allow administrators to manage variants.

### 7.4 Search and Filtering

- FR-30 Search by name.
- FR-31 Filter by category.
- FR-32 Filter by price range.
- FR-33 Sort by price.
- FR-34 Display inventory status.

### 7.5 Shopping Cart

- FR-35 Add a variant to the cart.
- FR-36 Change quantity.
- FR-37 Remove an item.
- FR-38 Calculate the items subtotal.
- FR-39 Retain the customer's cart after logout.
- FR-40 Use the store's current prices in the cart.
- FR-41 Notify the customer of price changes before order creation.
- FR-42 Check inventory when the cart changes and before order creation.
- FR-43 Prevent quantities greater than available stock.
- FR-44 Calculate the final amount using trusted store data, not user-modifiable amounts.

### 7.6 Address and Checkout

- FR-45 Allow customers to save multiple addresses.
- FR-46 Set a default address.
- FR-47 Select a delivery address.
- FR-48 Calculate and display shipping cost.
- FR-49 Display the final summary before order creation.
- FR-50 Preserve a snapshot/version of the address and shipping cost used at order creation.

### 7.7 Orders

- FR-51 Allow logged-in and verified customers to place orders.
- FR-52 Record items, quantities, and prices at order time.
- FR-53 View the list of previous orders.
- FR-54 View order details.
- FR-55 View order status.
- FR-56 Allow the administrator to view and search all orders.
- FR-57 Allow the administrator to change order status according to the permitted lifecycle.
- FR-58 Keep the order amount fixed after creation, even if catalog prices change.
- FR-59 Expire unpaid orders after the specified period.
- FR-60 Handle order-cancellation requests through administrator contact in the first version.

### 7.8 Payments

- FR-61 Initiate an online payment.
- FR-62 Verify payment results through a valid gateway mechanism.
- FR-63 Record successful and failed payments.
- FR-64 Prevent a transaction result from being applied more than once.
- FR-65 Store the amount, time, status, and tracking/reference identifier.
- FR-66 Allow another attempt after a failed payment.
- FR-67 Synchronize order status with the verified payment result.

### 7.9 Inventory and Shipping

- FR-68 Allow the administrator to view stock for each variant.
- FR-69 Allow the administrator to adjust stock.
- FR-70 Record inventory changes and their reasons.
- FR-71 Prevent negative inventory.
- FR-72 Prevent overselling.
- FR-73 Deduct stock according to the reservation and payment policy.
- FR-74 Restore stock when an eligible order is cancelled.
- FR-75 Prevent multiple orders from selling the same last unit concurrently.
- FR-76 Release expired reservations.
- FR-77 Allow the administrator to view essential customer information.
- FR-78 Manage products and categories.
- FR-79 Manage orders.
- FR-80 View payment records.
- FR-81 Manage inventory.
- FR-82 Record and edit shipping information.
- FR-83 Record tracking codes.
- FR-84 Allow customers to view shipping status and tracking codes.

## 8. Business Rules

- BR-01 The store is single-vendor.
- BR-02 Purchasing requires an active account and a verified phone number.
- BR-03 Mobile numbers must be unique.
- BR-04 Normal login uses a mobile number and password.
- BR-05 OTP is used for registration and password recovery.
- BR-06 Customers can only view their own information.
- BR-07 Administrative operations are restricted to administrators.
- BR-08 Price and inventory are maintained at the variant level.
- BR-09 SKU must be unique.
- BR-10 Inactive or out-of-stock variants cannot be purchased.
- BR-11 Cart prices reflect current prices.
- BR-12 Order prices remain fixed after order creation.
- BR-13 The order amount is calculated from items and shipping cost.
- BR-14 The final amount cannot be negative.
- BR-15 Negative inventory is prohibited.
- BR-16 Overselling is prohibited.
- BR-17 Payment results must be valid and traceable.
- BR-18 A transaction result is applied only once.
- BR-19 An unpaid order expires after the specified period.
- BR-20 Financial and operational records must not be lost through deletion of data.
- BR-21 A product with order history is deactivated rather than permanently deleted.
- BR-22 The order address is independent of subsequent changes to the address book.
- BR-23 Administrator inventory adjustments must be traceable and include a reason.
- BR-24 Order cancellation is handled through the administrator in the first version.

## 9. Order Status Lifecycle

Proposed statuses:

1. **Pending Payment**
2. **Processing**
3. **Shipped**
4. **Delivered**
5. **Expired**
6. **Cancelled**

Rules:
- An order cannot enter Processing without valid payment.
- Delivered is the end of the normal lifecycle.
- A late payment for an expired order must not automatically reactivate the order without checking its status.
- Status transitions must be valid and traceable.
- The time and actor responsible for each status change must be recorded.

## 10. Inventory and Reservation Policy

Concepts:
- **Physical Stock:** The quantity of goods actually available.
- **Available Stock:** Physical stock minus the reserved quantity.

Proposed process:

1. Check available stock when creating an order.
2. If sufficient, reserve the required quantity for a limited period.
3. After valid payment, convert the reservation into a completed sale and reduce physical stock.
4. Release the reservation when payment expires.
5. Reservation, release, and stock deduction must be safe against duplicate execution.

The standard inventory reservation window is exactly 15 minutes from successful checkout reservation, and the normal payment deadline is 15 minutes from checkout. If payment status is unknown, the 15-minute timer alone does not authorize inventory release. Such cases enter reconciliation and the inventory hold remains until a verified negative payment result or an authorized safe resolution.

## 11. Non-Functional Requirements

- NFR-01 Passwords must be stored using a secure method; plaintext storage is prohibited.
- NFR-02 Access to account and order information must be controlled by ownership and role.
- NFR-03 All administrative operations require valid authorization.
- NFR-04 OTP must have time limits, attempt limits, and resend restrictions.
- NFR-05 Sensitive payment information must not be exposed or stored without a reason.
- NFR-06 Monetary amounts and order calculations must be accurate and consistent.
- NFR-07 Payment and inventory operations must resist duplicate and concurrent requests.
- NFR-08 Payments, order-status changes, and inventory adjustments must be traceable.
- NFR-09 The user interface must be Persian and right-to-left.
- NFR-10 Pages must be usable on mobile, tablet, and desktop.
- NFR-11 Error and success messages must be clear and understandable.
- NFR-12 The currency unit must be consistent across all pages.
- NFR-13 Requirements and rules must have identifiers and traceability.
- NFR-14 Order and payment records must be protected against accidental deletion.
- NFR-15 Listing and detail pages must perform adequately for the expected volume of a small-to-medium store.
- NFR-16 Forms must have labels, validation, and clear usage flows.

Numeric targets such as response time, concurrency capacity, and availability must be established during design and testing. Binding targets must not be defined without a real basis.

## 12. Financial Policies

### Currency Unit

The target market for the first version is Iran, and the displayed price currency is Toman. The technical design must prevent confusion between Rial and Toman.

### Precision and Rounding

All authoritative amounts are stored as integer Rial and displayed in Toman (10 Rial = 1 Toman). Valid amounts must be multiples of 10 Rial. Invalid values are rejected rather than silently rounded. Integer arithmetic is mandatory; floating-point monetary calculations are prohibited. The amount submitted to a gateway must follow that provider's official unit contract.

### Tax

Under the current assumption, no separate tax is added to an order. This assumption must be reviewed against legal requirements and business policy before the actual launch.

### Shipping

Shipping cost is fixed and configurable by the administrator in the MVP. The applied cost and policy must be recorded in the order so that later configuration changes do not alter previous orders.

### Discounts

Discount codes and campaigns are outside the MVP.

## 13. Constraints and Out-of-Scope Items

- Wholesale and B2B sales.
- Multi-vendor or marketplace functionality.
- Multiple branches or warehouses.
- A standalone mobile application.
- Customer loyalty and points.
- Reviews and ratings.
- Discount codes and advanced campaigns.
- Automatic integration with shipping companies.
- An independent accounting system.
- Advanced analytical and financial reports.
- Multiple languages and currencies.
- Returns and automatic refunds.
- Multiple administrative roles.

## 14. Assumptions

1. The store is single-vendor.
2. Target customers are ordinary consumers.
3. The first-version market is Iran.
4. The primary language is Persian and the displayed price currency is Toman.
5. The administrator handles product, inventory, and order operations.
6. Purchasing requires an active account and verified phone number.
7. SMS is required for registration and password-recovery OTP in Production; no provider is selected. Development/test-only console or fake adapters are permitted.
8. Online payment is designed around one provider-independent gateway interface. No real provider is selected; real checkout remains disabled until a provider adapter and credentials are configured.
9. Shipping cost is fixed and configurable in the MVP.
10. The customer's cart is retained after logout.
11. Cancellation and returns are handled through contact with the store in the first version.

## 15. High-Level Acceptance Criteria

### AC-01 Registration

- Duplicate phone numbers are rejected.
- A valid OTP completes registration.
- Incorrect or expired codes are rejected.
- Attempt and resend limits are enforced.

### AC-02 Password Recovery

- The customer can start recovery using a mobile number.
- A new password can only be set after valid OTP verification.
- A consumed or expired code cannot be reused.

### AC-03 Catalog

- Guests can view active products.
- Out-of-stock products remain visible but cannot be purchased.
- Variants, prices, and inventory are clear.

### AC-04 Cart

- Items can be added, removed, and have their quantities changed.
- The customer's cart remains available after logout and subsequent login.
- Price changes are communicated.
- Quantities greater than available stock are rejected.

### AC-05 Orders

- Guests and unverified accounts cannot place orders.
- Items, prices, address, and shipping cost are recorded in the order.
- The final amount is displayed before payment.

### AC-06 Payments

- Results are verified through a valid mechanism.
- Successful and failed payments are recorded.
- Duplicate results are not applied again.
- Failed payments allow another attempt.

### AC-07 Inventory

- Overselling is impossible.
- Concurrent purchases of the last available unit do not create negative inventory.
- Expired reservations are released.
- Administrative inventory changes are traceable.

### AC-08 Administration and Data Ownership

- The administrator can manage products, variants, inventory, and orders.
- Customers cannot access administrative operations.
- A customer cannot view another customer's order by changing an identifier.

## 16. Error and Edge Cases for Testing

1. Incorrect or expired OTP entry.
2. Repeated OTP resend requests.
3. Concurrent registration attempts using the same mobile number.
4. Another customer purchases the last unit after it has been added to the cart.
5. A price change between viewing a product and creating an order.
6. A quantity request greater than available stock.
7. Page closure or connection loss during payment.
8. Successful payment without the customer's browser returning.
9. Multiple submissions of the same payment result.
10. A payment result arriving after order expiration.
11. Deactivation of a product that exists in an old order.
12. Price changes after order creation.
13. Customer address changes after order creation.
14. Two customers concurrently purchasing the last unit.
15. Administrator inventory adjustment concurrent with order creation.
16. A customer attempting to view another person's order.
17. A guest or unverified account attempting checkout.
18. Retrying after a failed payment.
19. Order expiration and reservation release.
20. Order cancellation after stock deduction, including evaluation of stock restoration.

## 17. Content and User Interface Principles

- The interface must be Persian and right-to-left.
- Coffee and accessories categories must be clear.
- Price, currency unit, and inventory status must be readable.
- Variant selection must be clear before adding an item to the cart.
- Forms must request only essential information.
- Errors must appear near where they occur and use understandable language.
- Sensitive operations such as order creation and inventory adjustment must provide clear outcomes.
- Pages must be usable at different screen sizes.

Essential product-page information:
- Name and category.
- Images.
- Description.
- General and specialized attributes.
- Selectable variants.
- Price and inventory for each variant.
- Quantity and Add to Cart.

Essential order-details information:
- Order identifier and date.
- Items, variants, and quantities.
- Unit price at order time and items subtotal.
- Shipping cost and final amount.
- Order and payment status.
- Address at the time of order.
- Shipping information and tracking code, if available.

## 18. Security, Privacy, and Operations

- Passwords must never be stored as plaintext.
- OTP must not be usable after expiration or consumption.
- OTP sending must be rate-limited to prevent abuse.
- Personal information must only be used for permitted store purposes.
- Order access must be controlled by ownership.
- Important administrative operations must be logged.
- The payment amount must not be accepted from browser data that can be manipulated.
- Payment results must be verified through a valid gateway method.
- Financial and inventory operations must be resistant to duplicate execution.
- Internal errors must not expose sensitive information.
- Backup and recovery follow the finalized operational policy in Section 19.7 and the Technical Architecture Document.

## 19. Finalized Policies and External Dependencies

The following table replaces the previous Open Items register. A provider being intentionally unselected is an external dependency, not an unresolved business rule.

| Topic | Final MVP Decision | Remaining External Dependency / Launch Check |
|---|---|---|
| SMS Provider | Provider-independent SMS adapter; development/test console adapter only | Select provider and configure real credentials before Production OTP |
| OTP Validity | 2 minutes | None |
| OTP Attempt Limit | 5 attempts; resend cooldown 60 seconds | None |
| OTP Rate Limits | 5 issuances per mobile number per hour; 10 per IP per hour | None |
| OTP Lockout | After 5 invalid attempts, invalidate challenge and block new issuance for 15 minutes | None |
| Payment Gateway | Provider-independent gateway adapter; fake gateway only in development/tests | Select provider, configure credentials and callback/verification |
| Payment Deadline | 15 minutes from checkout | None |
| Inventory Reservation | Exactly 15 minutes from successful checkout reservation | Unknown payment exception is governed by reconciliation |
| Unknown Payment | Never release inventory solely because timer expires; reconcile and escalate after 24 hours | Provider's actual verification/lookup capabilities must be implemented |
| Payment Attempts | Maximum 3 per order during normal payment window | None |
| Order Cancellation | Unpaid cancellation through authorized admin workflow; paid cancellation requires manual review | Store's manual operational process |
| Returns and Refunds | Automatic refunds and returns workflow excluded from MVP | Legal/customer-service policy before launch |
| Tax | No separate tax calculation in MVP | Review applicable legal requirements before launch |
| Monetary Precision | Integer Rial, display Toman; amounts multiples of 10 Rial; no rounding | None |
| Shipping Cost | One fixed administrator-configurable fee | Admin must configure fee before checkout is enabled |
| Shipping Geography | Nationwide Iran; no regional pricing or carrier integration | Operational ability to deliver nationwide |
| Address Fields | Recipient name/mobile, province, city, 10-digit postal code, full address, building number, optional unit and delivery note | None |
| Profile Fields | First name, last name, mobile number, optional email, password management | None |
| Guest Cart | Excluded | None |
| Cart Merging | Not applicable; guest cart is excluded | None |
| Stock Restoration | Only after authorized confirmation that goods are eligible for resale; audit required | Operational administrator review |
| Order Notifications | OTP is required; order-status SMS is not required in MVP | Optional future notification provider/channel |
| Media Storage | Local Docker volume in development; configurable S3-compatible storage in Production | Select storage provider and configure credentials before Production media use |
| Admin Interface | Django Admin; no separate React admin dashboard | None |
| Password Policy | Minimum 10 characters; Django validators and common-password checks | None |
| API Pagination | Default 20; maximum 100 | None |
| Idempotency | Required for checkout and payment initiation/callback processing | None |
| Order Number | Unique, non-sequential public number with project prefix | None |
| Backup | Encrypted daily; 30-day retention; monthly restore test; RPO 24h/RTO 8h targets | Production backup destination and operational ownership |
| Logs and Audit | Operational logs 30 days; business audit at least one year | Production log retention infrastructure |

### 19.1 OTP Lifecycle and Account Rules

- OTP is 6 numeric digits, valid for 2 minutes, single-use, and stored only as a secure hash.
- Registration and password-recovery challenges are purpose-bound and cannot be interchanged.
- A newly issued challenge invalidates the previous challenge for the same purpose.
- Generate OTPs using a cryptographically secure random generator. Never write OTP values to logs.
- A new account remains unverified until registration OTP verification succeeds.
- Repeated registration for an already verified number must not create another account.
- Repeated registration for an existing unverified account may initiate a new challenge subject to rate limits; it must not silently replace the existing account password.
- Normal login uses mobile number and password, without OTP.
- Password-recovery responses must not reveal whether the mobile number exists.
- Failed SMS delivery must not activate or verify an account.
- Until a real SMS provider is configured, Production OTP-dependent actions return a controlled service-unavailable response. Development and automated tests may use a console/fake adapter.

### 19.2 Payment, Reservation, and Reconciliation Rules

- The normal payment deadline is 15 minutes from checkout.
- The standard inventory reservation window is exactly 15 minutes from successful checkout reservation.
- These standard timers are distinct from an exceptional hold caused by an unknown payment outcome.
- Maximum payment attempts per order during the normal payment window: 3.
- A successful payment is accepted only after server-to-server verification. Browser redirects are not proof of payment.
- Verified failure may release inventory. Unknown payment status must never be treated as failure.
- Reconciliation runs immediately, then after 1, 5, and 15 minutes, and every 30 minutes thereafter up to 24 hours.
- After 24 hours, unresolved cases are escalated to an administrator. This threshold does not automatically release inventory.
- Inventory remains held until a verified negative payment result or an authorized resolution establishes that release is safe.
- Late successful payments are recorded idempotently. If fulfillment is no longer possible, the order is escalated for manual resolution. Automatic refunds are outside the MVP.

### 19.3 Order and Payment Statuses

Order statuses:
- Pending Payment
- Processing
- Shipped
- Delivered
- Expired
- Cancelled

Payment Attempt statuses:
- Created
- Initiation Pending
- Awaiting Customer
- Verification Pending
- Succeeded
- Failed
- Expired
- Reconciliation Required

Order and Payment states are independent. Every order transition must record previous and new state, actor, timestamp, and reason. Expired and Cancelled orders are not automatically reactivated.

### 19.4 Cancellation and Stock Restoration

- Unpaid orders may be cancelled through an authorized administrative workflow.
- Paid-order cancellation requires manual review; automatic refund is excluded.
- Paid cancellation must record manual/external refund reference and confirmation.
- Stock is restored only after an administrator confirms the goods are physically eligible for resale.
- Shipped orders do not automatically restore stock.
- Every stock adjustment requires a reason and an auditable stock movement.

### 19.5 Financial, Cart, Shipping, and Data Rules

- Store all authoritative monetary values as integer Rial and display Toman.
- All valid amounts are multiples of 10 Rial; reject invalid values rather than rounding.
- Guest cart and Guest Checkout are excluded. Cart is available only to authenticated customers and persists after logout.
- Adding products to cart does not reserve inventory.
- Maximum quantity per variant in a cart: 10.
- Normalize Iranian mobile numbers to canonical international format using ASCII digits.
- Snapshot order address, item prices, and shipping fee at order creation.
- Shipping is nationwide Iran with one fixed configurable fee, no regional differentiation, no free-shipping threshold, and no automatic carrier integration.
- Checkout remains unavailable until the shipping fee is configured.

### 19.6 Identifiers, Media, and Administration

- UUID public identifiers are approved only for User and Address; do not extend them to other entities without authorization.
- Public order number is unique, non-sequential, and uses a recognizable project prefix.
- Inventory belongs to ProductVariant.
- Use structured product fields rather than a generalized dynamic attribute engine.
- Development images use local Docker volume storage; Production uses configurable S3-compatible object storage.
- Maximum image size is 5 MB; allowed formats are JPEG, PNG, and WebP, with actual file-type validation.
- Django Admin is the MVP administration interface. A separate React admin dashboard and a separate warehouse-staff role are excluded.

### 19.7 Security and Operations

- Access Token lifetime: 15 minutes; Refresh Token lifetime: 7 days.
- Refresh rotation and revocation are enabled.
- Access Token is stored in React memory only; Refresh Token is stored in an HttpOnly, Secure, host-only Cookie in Production with SameSite=Lax and a restricted authentication path.
- Cookie-based refresh/logout requires CSRF protection. Production CORS uses an explicit origin allowlist; wildcard CORS with credentials is prohibited.
- Minimum password length: 10 characters; use Django password validators and common-password checks.
- Rate-limit repeated failed login attempts.
- Operational logs are retained at least 30 days; business audit records at least one year.
- Encrypted daily backups are retained 30 days; perform a restoration test monthly.
- Target RPO is 24 hours and target RTO is 8 hours.
- Never log passwords, OTPs, access/refresh tokens, or provider secrets.

### 19.9 Development and Verification Discipline

The project must be developed using strict Test-Driven Development from the very first implementation activity. For every feature and business rule, write and run the relevant failing automated test before implementing the functionality, make it pass, and refactor while keeping tests green (Red-Green-Refactor). Testing must continue throughout development; it must not be postponed until after implementation. The detailed test infrastructure, tooling, and execution requirements are defined in the Technical Architecture Document.

### 19.8 Implementation Readiness

The current implementation mission authorizes building the complete project from scratch. Any earlier requirement for repeated stage-by-stage authorization is superseded. The decisions in this section are final for the MVP and must not be reopened during implementation.

No real SMS, payment, or Production media provider may be fabricated. Provider-independent interfaces and development-only adapters must allow the project and its automated tests to be completed without real provider credentials. Production functionality requiring a missing provider must remain explicitly unavailable until configured and verified.

## 20. MVP Scope

### Included in the First Version

- Registration, mobile verification, login, and password recovery.
- Catalog and categories.
- Basic search, filtering, and sorting.
- Product, image, and variant management.
- Pricing and inventory.
- Shopping cart and cart retention after logout.
- Address management.
- Order creation and fixed shipping cost.
- Online payment through one gateway.
- Order and inventory management.
- Recording shipping information and tracking.
- Administration panel with one role.

### Excluded from the First Version

- B2B, multi-vendor, multiple warehouses, and branches.
- Standalone application.
- Reviews, ratings, and customer loyalty.
- Discount codes and campaigns.
- Automatic shipping integration.
- Accounting and advanced reporting.
- Multiple languages and currencies.
- Returns and automatic refunds.
- Multiple administrative roles.

## 21. Roadmap After Analysis Approval

1. Review and finalize requirements and open items.
2. Prepare the final SRS with precise and testable requirements.
3. Model registration, purchasing, payment, inventory, and shipping processes.
4. Model roles and permissions.
5. Design wireframes for public, customer, and administration pages.
6. Design the domain, entities, and data relationships.
7. Complete technical design and technology selection.
8. Implement from the first activity using strict TDD (Red-Green-Refactor) for every feature.
9. Perform functional, security, payment, and inventory regression testing throughout development and before release.
10. Prepare release, backup, and operational documentation.

## 22. Glossary

| Term | Meaning |
|---|---|
| B2C | Selling directly to the end consumer |
| MVP | Minimum Viable Product for the core value journey |
| SRS | Software Requirements Specification |
| Functional Requirement | A capability the system must perform |
| Non-Functional Requirement | A quality or constraint on how a capability is delivered |
| Business Rule | A rule governing business behavior |
| OTP | One-Time Password |
| SKU | Unique identifier for an item or product variant |
| Variant | A purchasable product variation |
| Inventory | Stock of goods |
| Reservation | Temporary reservation of inventory |
| Payment Gateway | Online payment gateway |
| Idempotency | Preventing repeated operations from producing repeated effects |
| Acceptance Criteria | Criteria for accepting and completing a requirement |
| Wireframe | Preliminary layout of page components |

## 23. Summary

The store is a single-vendor B2C business selling coffee and accessories. Product browsing is public. Purchasing requires an active account and a verified mobile number. Registration and password recovery use OTP; normal login uses a mobile number and password. The customer's cart is retained after logout. Cart prices are current, while the price of a created order remains fixed. Online payment, inventory management, order management, and shipping are included in the MVP.

This document is the finalized business analysis baseline for the MVP and must be read together with the Technical Architecture Document. Technical implementation details are governed by the Technical Architecture Document and the finalized policies in Section 19. The intentionally unselected third-party providers are external deployment dependencies, not unresolved business requirements.
