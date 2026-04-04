# Vibecoded Apps — Merchant & Rider Dashboards

Two companion React Native apps vibe-coded alongside E's core platform. Both are fully functional, running in production on real devices, and integrated end-to-end with the same backend that powers the main food ordering agent.

---

## Merchant App

A mobile dashboard for restaurant partners to manage their live operations — orders, menu, analytics, and payouts — all from their phone.

<table>
  <tr>
    <td align="center"><img src="merchant-app/orders-dashboard.png" width="180"/><br/><sub>Live Orders</sub></td>
    <td align="center"><img src="merchant-app/orders-ready-for-pickup.png" width="180"/><br/><sub>Ready for Pickup</sub></td>
    <td align="center"><img src="merchant-app/analytics-overview.png" width="180"/><br/><sub>Analytics Overview</sub></td>
    <td align="center"><img src="merchant-app/analytics-revenue-trend.png" width="180"/><br/><sub>Revenue Trend</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="merchant-app/menu-management.png" width="180"/><br/><sub>Menu Management</sub></td>
    <td align="center"><img src="merchant-app/order-history.png" width="180"/><br/><sub>Order History</sub></td>
    <td align="center"><img src="merchant-app/settings-business-info.png" width="180"/><br/><sub>Business Profile</sub></td>
    <td align="center"><img src="merchant-app/settings-banking.png" width="180"/><br/><sub>Banking & Payouts</sub></td>
  </tr>
</table>

### What's Built

**Live Orders**
Real-time order feed with status filters (New → Preparing → Ready → Rider Assigned). Each order card shows customer name, delivery address, items, and total. Merchants can accept or reject incoming orders with one tap. Once an order is ready, the app generates a 4-digit pickup PIN that the rider must confirm at pickup — preventing fraud and mis-deliveries.

**Analytics**
Today / 7-day / 30-day views showing total revenue, acceptance rate, delivered and cancelled counts, peak hour, and average order value. Revenue trend rendered as a bar chart across hourly time buckets.

**Menu Management**
Full menu CRUD — add, edit, delete items. Toggle item availability on/off in real time (so sold-out items stop appearing to customers instantly). Items are grouped by category (Breakfast, Snacks, etc.).

**Order History**
Searchable log of all past orders with status labels (Completed / Delivered / Cancelled), timestamps, and earnings. Header shows lifetime delivery count and total earned.

**Settings**
Business profile (owner name, restaurant name, address, category, phone, hours, avg prep time). Banking details for payouts (account holder, account number, IFSC, UPI ID). Approval badge shown once the restaurant is verified. Dark mode toggle.

---

## Rider App

A mobile dashboard for delivery partners. Handles the full delivery lifecycle — going online, receiving orders, PIN-based pickup confirmation, and navigation to the customer.

<table>
  <tr>
    <td align="center"><img src="rider-app/dashboard.png" width="180"/><br/><sub>Dashboard</sub></td>
    <td align="center"><img src="rider-app/new-order-offer.png" width="180"/><br/><sub>New Order Offer</sub></td>
    <td align="center"><img src="rider-app/pickup-pin-entry.png" width="180"/><br/><sub>Pickup PIN Entry</sub></td>
    <td align="center"><img src="rider-app/pickup-pin-confirmed.png" width="180"/><br/><sub>PIN Confirmed</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="rider-app/out-for-delivery.png" width="180"/><br/><sub>Out for Delivery</sub></td>
    <td align="center"><img src="rider-app/earnings.png" width="180"/><br/><sub>Earnings</sub></td>
    <td align="center"><img src="rider-app/settings.png" width="180"/><br/><sub>Settings</sub></td>
    <td></td>
  </tr>
</table>

### What's Built

**Dashboard / Home**
Online/offline toggle (slide to go online). Shows today's earnings, trip count, and star rating at a glance. "Listening for Orders" state with contextual tips (e.g. best zones to stay in during peak hours).

**Order Flow**
Full end-to-end delivery lifecycle:
1. New order notification pops up with restaurant pickup address
2. Rider accepts → enters 4-digit pickup PIN (merchant shows the matching code)
3. PIN confirmed → status flips to "Out for Delivery"
4. Navigate to customer → mark delivered

**Earnings**
Today / Week / Month breakdown. Shows gross earnings, net after 5% platform commission, trip count, and daily target progress bar. Payouts every Monday.

**Settings**
Rider profile with online status indicator. Preferences for dark mode and order notifications. App version and Rider ID displayed.

### Recent Improvements
- Persistent online status — saved to device storage, survives app restarts and crashes
- Dynamic slider width — adapts to screen rotation and foldable devices via `useWindowDimensions`
- Slider label animation — smooth fade linked to thumb position via interpolation
- SafeAreaView globally applied — notches, Dynamic Islands, and Android gesture bars all handled
- Removed duplicate logout from HomeScreen — sign-out now lives exclusively in Settings with a confirmation modal
- Android build fixed — patched `Promise.kt` Kotlin signature mismatch (RN 0.84 + expo-modules-core); fix persists via `patch-package`
- Full end-to-end order flow verified: send order → merchant accepts → rider receives offer on device ✅

---

## Where We're Going

### Critical
- **Stale closure in panResponder** — slider's `panResponder` closes over a stale `toggleOnline` ref; fix with `useCallback` + proper `useMemo` dep array
- **Period filter is fake** — Today / Week / Month on EarningsScreen changes label only, data is identical; needs real period-specific data from backend (or a "Coming soon" badge in the interim)

### Improvements
- **Real rider ratings** — currently hardcoded at ⭐ 4.9; needs to pull from rider profile API
- **Earnings label fix** — "Last session" label shows live running totals; rename to "Today so far"
- **Configurable daily target** — ₹1500 is hardcoded; let riders set their own goal via a modal (persist with AsyncStorage or sync to backend)
- **Centralise commission rate** — 5% is hardcoded separately in `EarningsScreen` and `HomeScreen`; move to `constants/platform.ts`
- **Notification toggle** — switch currently only updates local state; needs to wire up `expo-notifications`, request permissions, and sync with backend
- **Error states** — silent failures when backend is down leave screens showing ₹0 with no feedback; add error banners + retry buttons
- **GPS** — replace `navigator.geolocation` in `ActiveDeliveryScreen` with `expo-location` for reliable native GPS
- **Android back button** — no `BackHandler` implemented; back-press behaviour on Android is undefined
- **TypeScript** — `any` types throughout both codebases; strict typing deferred

### Polish
- Truncate Rider ID to first 8 chars with long-press-to-copy
- Fix title-case formatter for vehicle type (e.g. "TWO WHEELER" → "Two Wheeler")
- Rotate tip text based on time of day / day of week instead of the static "Lunch rush 12–2 PM" message
