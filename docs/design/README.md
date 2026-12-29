# UI mockups for the final demo

Proposed interface for the screens of the app, on desktop and phone. These are suggestions, not a specification: **working screens come first**, then as much of the new design as fits. The images are static mockups with made-up data.

The interface stays in English. If you take anything from here, take these three things first:

- the same components on every page,
- good contrast,
- one main element on each screen.

## Colours and type

Font: Nunito, with weight 900 for titles and large numbers.

| Use | Colour |
|---|---|
| Actions | `#2e7d32` |
| Navigation | `#6f554c` |
| Urgent (high risk blocks, delete) | `#93352c` |
| Text | `#1f2b22` |
| Muted text | `#525c54` |
| Page background | `#e9eee4` |
| Borders | `#d3dccf` |
| Mint accent | `#c5e1a5` |
| Risk: high, moderate, low | `#b9534b`, `#d3b333`, `#63a775` |

Risk is never shown by colour alone: a text label goes with it.

Buttons are pill shaped. Cards and inputs have rounded corners (14 to 28 px).

Satellite imagery in the mockups: Esri World Imagery.

## 1. Sign in

<img src="screens/01-login-desktop.jpg" width="640" alt="Sign in, desktop">
<img src="screens/01-login-phone.jpg" width="180" alt="Sign in, phone">

- "Forgot password?" and "Keep me signed in".

## 2. Create account

<img src="screens/02-register-desktop.jpg" width="640" alt="Create account, desktop">
<img src="screens/02-register-phone.jpg" width="180" alt="Create account, phone">

- A name field and a password strength hint.

## 3. Reset password: request

<img src="screens/03-forgot-desktop.jpg" width="640" alt="Reset password: request, desktop">
<img src="screens/03-forgot-phone.jpg" width="180" alt="Reset password: request, phone">

- The message never says whether an account exists for that address.

## 4. Reset password: new password

<img src="screens/04-newpass-desktop.jpg" width="640" alt="Reset password: new password, desktop">
<img src="screens/04-newpass-phone.jpg" width="180" alt="Reset password: new password, phone">

- Opened from the link in the email.

## 5. Field map (also replaces the Risk page)

<img src="screens/05-map-desktop.jpg" width="640" alt="Field map (also replaces the Risk page), desktop">
<img src="screens/05-map-phone.jpg" width="180" alt="Field map (also replaces the Risk page), phone">
<img src="screens/05-map-phone-map.jpg" width="180" alt="Field map (also replaces the Risk page), phone-map">

- The parcel list is on the right, with one control in each corner of the map.
- On a phone the list is the main screen and "Open map" shows the map full screen.
- Menu: sidebar on desktop, bottom bar on phone.

## 6. Add a parcel

<img src="screens/06-add-desktop.jpg" width="640" alt="Add a parcel, desktop">
<img src="screens/06-add-phone.jpg" width="180" alt="Add a parcel, phone">

- On desktop the form takes the place of the list, so it does not cover the map.

## 7. First parcel (new account)

<img src="screens/07-empty-desktop.jpg" width="640" alt="First parcel (new account), desktop">
<img src="screens/07-empty-phone.jpg" width="180" alt="First parcel (new account), phone">

- Says what to do instead of showing an empty map.

## 8. Parcel detail

<img src="screens/08-parcel-desktop.jpg" width="640" alt="Parcel detail, desktop">
<img src="screens/08-parcel-phone.jpg" width="180" alt="Parcel detail, phone">

- One main element: the risk and the diagnose button. Everything else is secondary.
- "Diagnose a leaf" opens the diagnosis with this parcel already selected.

## 9. Delete a parcel

<img src="screens/09-delete-desktop.jpg" width="640" alt="Delete a parcel, desktop">
<img src="screens/09-delete-phone.jpg" width="180" alt="Delete a parcel, phone">

- The confirmation says what will be lost.

## 10. Leaf diagnosis

<img src="screens/10-diagnosis-desktop.jpg" width="640" alt="Leaf diagnosis, desktop">
<img src="screens/10-diagnosis-phone.jpg" width="180" alt="Leaf diagnosis, phone">

- One sentence about the photo. Recent checks stay small.

## 11. Diagnosis result

<img src="screens/11-result-desktop.jpg" width="640" alt="Diagnosis result, desktop">
<img src="screens/11-result-phone.jpg" width="180" alt="Diagnosis result, phone">

- The photo is the main element. The switch shows the areas that mattered to the model.
- The "What to do" texts come from the ML team.

## 12. Alerts

<img src="screens/12-alerts-desktop.jpg" width="640" alt="Alerts, desktop">
<img src="screens/12-alerts-phone.jpg" width="180" alt="Alerts, phone">

- First what needs attention now, then the history as simple rows.

## 13. Profile

<img src="screens/13-profile-desktop.jpg" width="640" alt="Profile, desktop">
<img src="screens/13-profile-phone.jpg" width="180" alt="Profile, phone">

- One centred column with the settings as rows.

## 14. Subscription

<img src="screens/14-subscription-desktop.jpg" width="640" alt="Subscription, desktop">
<img src="screens/14-subscription-phone.jpg" width="180" alt="Subscription, phone">

- Plans, limits and prices are examples only. The backend team decides them.

## 15. Simulated payment

<img src="screens/15-checkout-desktop.jpg" width="640" alt="Simulated payment, desktop">
<img src="screens/15-checkout-phone.jpg" width="180" alt="Simulated payment, phone">

- Clearly marked as simulated. No card details are asked for.

## 16. Shared components

<img src="screens/16-components-desktop.jpg" width="640" alt="Shared components, desktop">

- The same buttons, inputs, dropdown and colours on every page.
