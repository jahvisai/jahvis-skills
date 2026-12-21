// The scoring table. Change points and limits here. Every area must still add up to its "points", and the areas to 100.
export const PASS_MARK = 80;
export const MAX_FIXES = 7;

export const LIMITS = {
  headline_overlap: 0.5, // share of the ad headline's main words that the page headline repeats. Our own rule.
  max_fields: 5, // visible form fields for the default offer type ('lead'). Other types: see OFFER_TYPES below.
  lcp_good: 2500, lcp_poor: 4000, // milliseconds. Google's "good" and "poor" lines.
  cls_good: 0.1,
  weight_kb: 1500, // first load on a phone. Our own rule.
  load_ms: 6000, // full load on a slow phone line. Our own rule.
  tap_px: 44, // main button height
  text_contrast: 4.5, // normal text. Large text needs 3.
  text_contrast_large: 3,
  popup_share: 0.4,
};

// by: "measured" = the script decides. "judged" = Claude decides, by looking at the screenshots and the text.
export const AREAS = [
  { id: 'message', name: 'Message match with the ad', points: 20, checks: [
    { id: 'headline_repeats_ad', by: 'measured', points: 5, what: 'The page headline repeats the main words of the ad' },
    { id: 'ad_numbers_on_page', by: 'measured', points: 3, what: 'Every price and number in the ad headline is on the page' },
    { id: 'same_promise', by: 'judged', points: 6, hard: true, what: 'The page gives the same offer, price and terms as the ad' },
    { id: 'same_look', by: 'judged', points: 6, what: 'A person who tapped the ad knows in 1 second they are in the right place' }] },
  { id: 'offer', name: 'Offer', points: 15, checks: [
    { id: 'clear_result', by: 'judged', points: 5, what: 'The first screen says what the person gets' },
    { id: 'clear_price', by: 'judged', points: 4, what: 'The price, a "from" price, or "free" is easy to find' },
    { id: 'low_risk', by: 'judged', points: 3, what: 'A refund, guarantee or "no payment today" takes away the risk' },
    { id: 'reason_now', by: 'judged', points: 3, what: 'There is a true reason to act now' }] },
  { id: 'proof', name: 'Proof', points: 15, checks: [
    { id: 'specific_proof', by: 'judged', points: 6, what: 'Proof has names, numbers or dates, not "everyone loves us"' },
    { id: 'proof_near_form', by: 'judged', points: 5, what: 'Proof is seen before or beside the form' },
    { id: 'proof_checkable', by: 'judged', points: 4, what: 'A visitor could check the proof (where the review is from, a license, an address)' }] },
  { id: 'form', name: 'Form friction', points: 15, checks: [
    { id: 'field_count', by: 'measured', points: 5, what: 'Few fields to fill in' },
    { id: 'field_labels', by: 'measured', points: 3, what: 'Every field has a label that stays when you type' },
    { id: 'field_types', by: 'measured', points: 2, what: 'Email and phone fields open the right phone keyboard and can fill themselves' },
    { id: 'button_words', by: 'measured', points: 1, what: 'The button says what happens, not "Submit"' },
    { id: 'only_needed', by: 'judged', points: 4, what: 'Every question is needed for the first call back' }] },
  { id: 'phone', name: 'Phone', points: 10, checks: [
    { id: 'no_sideways', by: 'measured', points: 3, what: 'The page does not slide sideways' },
    { id: 'action_first_screen', by: 'measured', points: 3, what: 'A button or the form is on the first phone screen, or a button stays in view' },
    { id: 'tap_size', by: 'measured', points: 2, what: 'The main button is tall enough for a thumb' },
    { id: 'contrast', by: 'measured', points: 2, what: 'The text stands out from its background' }] },
  { id: 'speed', name: 'Speed', points: 10, checks: [
    { id: 'lcp', by: 'measured', points: 5, what: 'The biggest item in view shows fast on a slow phone line' },
    { id: 'cls', by: 'measured', points: 2, what: 'The page does not jump while it loads' },
    { id: 'weight', by: 'measured', points: 2, what: 'The page is light' },
    { id: 'load_time', by: 'measured', points: 1, what: 'The whole page loads in a few seconds' }] },
  { id: 'policy', name: 'Policy', points: 15, checks: [
    { id: 'privacy_link', by: 'measured', points: 4, hard: true, what: 'A privacy policy link is there and opens' },
    { id: 'consent', by: 'measured', points: 2, what: 'The form says what the person agrees to, and no box is ticked for them' },
    { id: 'no_cover', by: 'measured', points: 1, what: 'No pop-up covers the page when it opens' },
    { id: 'honest_timer', by: 'measured', points: 1, hard: true, what: 'A countdown does not start again for each visitor' },
    { id: 'claims_backed', by: 'judged', points: 4, hard: true, what: 'Health, money and legal claims have proof beside them, and nothing is promised as certain' },
    { id: 'honest_urgency', by: 'judged', points: 3, hard: true, what: 'Deadlines and "spots left" are true' }] },
];

export const checks = AREAS.flatMap((a) => a.checks.map((c) => ({ ...c, area: a.id })));

// What a page may reasonably ask for and show, by offer type. Our own rules, not Google's or Meta's.
// max_fields: visible form fields before points come off (each extra field costs 25% of field_count's points).
// price: how "clear_price" is judged for this type. Claude reads this text when it scores.
export const OFFER_TYPES = {
  lead: { max_fields: 5, label: 'Lead form (quote, visit, call back)', price: 'A price, an honest "from" price, or "free" is easy to find. If the business cannot show a price, "free quote in 1 day" counts.' },
  newsletter: { max_fields: 2, label: 'Email list or free guide', price: 'It must say it is free. No price is expected; "free" near the button is full points.' },
  waitlist: { max_fields: 3, label: 'Waitlist or app signup', price: 'No price is expected before launch. Full points if the page says what joining costs (for example "free") or what the app will cost.' },
  trial: { max_fields: 4, label: 'Free trial or free class', price: 'The page must say what happens after the trial: the price after it, or "no card needed". Silence about the price after the trial is 0.' },
  consult: { max_fields: 6, label: 'Consultation or application (high ticket)', price: 'A price is often not shown for this kind of service. Full points for "free consultation" or a clear price range. 2 of 4 if neither is said but the page says what the first call is.' },
  checkout: { max_fields: 12, label: 'Checkout or order form', price: 'The total price, shipping and any extra fees must be visible before the person pays. A hidden fee is 0.' },
  donation: { max_fields: 6, label: 'Donation', price: 'There is no price. Full points if gift amounts are shown with what each one does, and the page says the person can choose another amount.' },
  event: { max_fields: 5, label: 'Event registration', price: 'The ticket price or "free" must be easy to find, with the date.' },
};
export const offerType = (t) => (OFFER_TYPES[String(t || 'lead').toLowerCase()] ? String(t || 'lead').toLowerCase() : null);
export const fieldLimit = (t) => OFFER_TYPES[offerType(t) || 'lead'].max_fields;
export const priceRule = (t) => OFFER_TYPES[offerType(t) || 'lead'].price;
